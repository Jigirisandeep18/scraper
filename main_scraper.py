#!/usr/bin/env python3
"""
MAIN INSOLVENCY SCRAPER - PRODUCTION VERSION
Extracts insolvency notices and sends email notifications
"""

import requests
from bs4 import BeautifulSoup
import sqlite3
import smtplib
import csv
import json
import re
import time
import schedule
from datetime import datetime, date
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict
import logging
import feedparser
import os

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class InsolvencyScraper:
    def __init__(self):
        self.base_url = "https://publishednotices.asic.gov.au"
        self.rss_url = f"{self.base_url}/rss"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        self.setup_database()
        self.load_config()

    def load_config(self):
        """Load email configuration"""
        self.email_config = {
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'sender_email': 'your-email@gmail.com',  # CHANGE THIS
            'sender_password': 'your-app-password',  # CHANGE THIS
            'recipients': ['recipient@example.com']  # CHANGE THIS
        }

        # Try to load from config file if it exists
        if os.path.exists('email_config.json'):
            try:
                with open('email_config.json', 'r') as f:
                    self.email_config.update(json.load(f))
            except:
                pass

    def setup_database(self):
        """Setup SQLite database"""
        self.conn = sqlite3.connect('insolvency_data.db', check_same_thread=False)

        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                company TEXT,
                notice_type TEXT,
                contact_person TEXT,
                phone_number TEXT,
                email_id TEXT,
                domain TEXT,
                director_name TEXT,
                linkedin_url TEXT,
                source_url TEXT,
                full_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(company, notice_type, date) ON CONFLICT IGNORE
            )
        ''')

        self.conn.execute('''
            CREATE TABLE IF NOT EXISTS scrape_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scrape_date DATE,
                records_found INTEGER,
                new_records INTEGER,
                source TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        self.conn.commit()
        logger.info("Database setup complete")

    def extract_company_domain(self, company_name):
        """Generate likely domain from company name"""
        if not company_name:
            return ""

        # Clean company name
        clean = re.sub(r'[^a-zA-Z0-9\s]', '', company_name.lower())
        words = clean.split()

        # Remove business suffixes
        suffixes = ['pty', 'ltd', 'limited', 'corporation', 'corp', 'inc', 'company', 'co']
        filtered = [w for w in words if w not in suffixes and len(w) > 2]

        if filtered:
            return f"{filtered[0]}.com.au"
        return ""

    def generate_emails(self, domain, contact_person=""):
        """Generate possible email addresses"""
        emails = []

        if domain:
            # Common business email prefixes
            prefixes = ['info', 'contact', 'admin', 'office', 'enquiries', 'reception']
            for prefix in prefixes:
                emails.append(f"{prefix}@{domain}")

        # If we have a contact person, generate personal email
        if contact_person and domain:
            names = contact_person.lower().split()
            if len(names) >= 2:
                # first.last@domain
                emails.append(f"{names[0]}.{names[-1]}@{domain}")
                # firstlast@domain
                emails.append(f"{names[0]}{names[-1]}@{domain}")

        return emails

    def extract_from_text(self, text):
        """Extract structured data from notice text"""
        # Extract company name (usually in caps)
        company_patterns = [
            r'([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORPORATION|CORP|INC))',
            r'([A-Z][A-Z\s&]{10,50})',  # Long uppercase text likely company name
        ]

        company = ""
        for pattern in company_patterns:
            match = re.search(pattern, text)
            if match:
                company = re.sub(r'\s+', ' ', match.group(1).strip())
                break

        # Extract contact person
        contact_patterns = [
            r'(?:Administrator|Liquidator|Receiver|Contact|Trustee)[\s:]+([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\s+(?:Administrator|Liquidator|Receiver))',
        ]

        contact_person = ""
        for pattern in contact_patterns:
            match = re.search(pattern, text)
            if match:
                contact_person = match.group(1).strip()
                break

        # Extract phone numbers
        phone_patterns = [
            r'(\+61\s?[2-9]\s?\d{4}\s?\d{4})',
            r'(0[2-9]\s?\d{4}\s?\d{4})',
            r'(\([0-9]{2}\)\s?\d{4}\s?\d{4})',
        ]

        phone = ""
        for pattern in phone_patterns:
            match = re.search(pattern, text)
            if match:
                phone = match.group(1).strip()
                break

        # Extract existing email addresses
        email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        found_email = email_match.group(0) if email_match else ""

        # Determine notice type
        notice_type = "Insolvency Notice"
        if re.search(r'liquidat', text, re.IGNORECASE):
            notice_type = "Liquidation"
        elif re.search(r'administrat', text, re.IGNORECASE):
            notice_type = "Administration"
        elif re.search(r'receiver', text, re.IGNORECASE):
            notice_type = "Receivership"

        # Extract date
        date_match = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+\w+\s+\d{4})', text)
        notice_date = date_match.group(1) if date_match else datetime.now().strftime('%d/%m/%Y')

        return {
            'company': company,
            'contact_person': contact_person,
            'phone': phone,
            'found_email': found_email,
            'notice_type': notice_type,
            'date': notice_date
        }

    def scrape_rss_feed(self):
        """Scrape the RSS feed"""
        logger.info("Scraping RSS feed...")

        try:
            feed = feedparser.parse(self.rss_url)
            logger.info(f"RSS feed parsed: {len(feed.entries)} entries found")

            new_records = 0

            for entry in feed.entries:
                title = entry.get('title', '')
                description = entry.get('description', '')
                link = entry.get('link', '')

                # Combine title and description for analysis
                full_text = f"{title} {description}"

                # Extract structured data
                extracted = self.extract_from_text(full_text)

                if extracted['company']:  # Only process if we found a company
                    domain = self.extract_company_domain(extracted['company'])
                    emails = self.generate_emails(domain, extracted['contact_person'])

                    # Use found email or generate one
                    email_id = extracted['found_email'] or (emails[0] if emails else "")

                    # Save to database
                    try:
                        cursor = self.conn.execute('''
                            INSERT OR IGNORE INTO notices 
                            (date, company, notice_type, contact_person, phone_number, 
                             email_id, domain, source_url, full_text)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            extracted['date'], extracted['company'], extracted['notice_type'],
                            extracted['contact_person'], extracted['phone'], email_id,
                            domain, link, full_text
                        ))

                        if cursor.rowcount > 0:
                            new_records += 1
                            logger.info(f"Added: {extracted['company']}")

                    except Exception as e:
                        logger.error(f"Error saving record: {e}")

            self.conn.commit()
            return new_records

        except Exception as e:
            logger.error(f"Error scraping RSS: {e}")
            return 0

    def scrape_search_pages(self):
        """Scrape saved HTML search results"""
        logger.info("Scraping previously saved search results...")

        new_records = 0

        # Look for HTML files
        search_files = [f for f in os.listdir('.') if f.startswith('search_results_') and f.endswith('.html')]

        for filename in search_files:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()

                soup = BeautifulSoup(content, 'html.parser')
                page_text = soup.get_text(separator=' ')

                # Split into potential notice sections
                sections = re.split(r'\n\s*\n', page_text)

                for section in sections:
                    if len(section) > 100:
                        extracted = self.extract_from_text(section)

                        if extracted['company']:
                            domain = self.extract_company_domain(extracted['company'])
                            emails = self.generate_emails(domain, extracted['contact_person'])
                            email_id = extracted['found_email'] or (emails[0] if emails else "")

                            try:
                                cursor = self.conn.execute('''
                                    INSERT OR IGNORE INTO notices 
                                    (date, company, notice_type, contact_person, phone_number, 
                                     email_id, domain, source_url, full_text)
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                ''', (
                                    extracted['date'], extracted['company'], extracted['notice_type'],
                                    extracted['contact_person'], extracted['phone'], email_id,
                                    domain, f"search:{filename}", section[:1000]
                                ))

                                if cursor.rowcount > 0:
                                    new_records += 1
                                    logger.info(f"Added from {filename}: {extracted['company']}")

                            except Exception as e:
                                logger.error(f"Error saving record: {e}")

            except Exception as e:
                logger.error(f"Error processing {filename}: {e}")

        self.conn.commit()
        return new_records

    def export_to_csv(self):
        """Export all data to CSV with enhanced fields"""
        cursor = self.conn.execute('''
            SELECT date, company, notice_type, contact_person, phone_number, 
                   email_id, director_name, linkedin_url 
            FROM notices 
            ORDER BY created_at DESC
        ''')

        with open('insolvency_notices.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Date', 'Company', 'Notice Type', 'Contact Person',
                             'Phone Number', 'Email ID', 'Director Name', 'LinkedIn URL'])
            writer.writerows(cursor.fetchall())

        logger.info("Data exported to insolvency_notices.csv")

    def send_email_notification(self, new_records):
        """Send email notification"""
        if new_records == 0:
            return

        try:
            # Get recent records
            cursor = self.conn.execute('''
                SELECT date, company, notice_type, contact_person, phone_number, email_id
                FROM notices 
                ORDER BY created_at DESC 
                LIMIT 10
            ''')

            recent_notices = cursor.fetchall()

            # Create email
            subject = f"Insolvency Notices Update - {new_records} New Records"

            html_content = f"""
            <html>
            <body>
                <h2>Daily Insolvency Notices Report</h2>
                <p><strong>{new_records} new notices</strong> found on {datetime.now().strftime('%d %B %Y')}</p>

                <h3>Recent Notices:</h3>
                <table border="1" style="border-collapse: collapse;">
                    <tr>
                        <th>Date</th><th>Company</th><th>Type</th>
                        <th>Contact</th><th>Phone</th><th>Email</th>
                    </tr>
            """

            for notice in recent_notices:
                html_content += f"""
                    <tr>
                        <td>{notice[0]}</td><td>{notice[1]}</td><td>{notice[2]}</td>
                        <td>{notice[3]}</td><td>{notice[4]}</td><td>{notice[5]}</td>
                    </tr>
                """

            html_content += """
                </table>
            </body>
            </html>
            """

            # Send email
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.email_config['sender_email']
            msg['To'] = ', '.join(self.email_config['recipients'])

            html_part = MIMEText(html_content, 'html')
            msg.attach(html_part)

            server = smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port'])
            server.starttls()
            server.login(self.email_config['sender_email'], self.email_config['sender_password'])

            for recipient in self.email_config['recipients']:
                server.sendmail(self.email_config['sender_email'], recipient, msg.as_string())

            server.quit()
            logger.info(f"Email sent to {len(self.email_config['recipients'])} recipients")

        except Exception as e:
            logger.error(f"Error sending email: {e}")

    def log_scrape_session(self, records_found, new_records, source):
        """Log scraping session"""
        self.conn.execute('''
            INSERT INTO scrape_log (scrape_date, records_found, new_records, source, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (date.today(), records_found, new_records, source, 'success'))
        self.conn.commit()

    def run_daily_scrape(self):
        """Run complete daily scraping process"""
        logger.info("Starting daily scrape process")

        total_new = 0

        # Method 1: RSS Feed
        rss_new = self.scrape_rss_feed()
        total_new += rss_new
        self.log_scrape_session(rss_new, rss_new, 'RSS_FEED')

        # Method 2: Search pages
        search_new = self.scrape_search_pages()
        total_new += search_new
        self.log_scrape_session(search_new, search_new, 'SEARCH_PAGES')

        # Export data
        self.export_to_csv()

        # Send notification
        if total_new > 0:
            self.send_email_notification(total_new)

        logger.info(f"Daily scrape complete: {total_new} new records")

        return total_new

    def setup_daily_schedule(self):
        """Setup daily scheduled runs"""
        schedule.every().day.at("09:00").do(self.run_daily_scrape)
        logger.info("Scheduled daily scraping at 9:00 AM")

        while True:
            schedule.run_pending()
            time.sleep(60)


def setup_email_config():
    """Helper function to setup email configuration"""
    config = {
        'smtp_server': 'smtp.gmail.com',
        'smtp_port': 587,
        'sender_email': input("Enter your Gmail address: "),
        'sender_password': input("Enter your Gmail app password: "),
        'recipients': input("Enter recipient emails (comma separated): ").split(',')
    }

    config['recipients'] = [email.strip() for email in config['recipients']]

    with open('email_config.json', 'w') as f:
        json.dump(config, f, indent=2)

    print("Email configuration saved to email_config.json")


def main():
    print("INSOLVENCY SCRAPER - MAIN VERSION")
    print("=" * 50)

    # Setup email config if needed
    if not os.path.exists('email_config.json'):
        print("Setting up email configuration...")
        setup_email_config()

    scraper = InsolvencyScraper()

    print("\nChoose an option:")
    print("1. Run once now")
    print("2. Setup daily automated runs")
    print("3. Just export existing data to CSV")

    choice = input("Enter choice (1-3): ").strip()

    if choice == '1':
        new_records = scraper.run_daily_scrape()
        print(f"\nCOMPLETE! Found {new_records} new records")
        print("Check 'insolvency_notices.csv' for the data")

    elif choice == '2':
        print("Starting automated daily scraping...")
        print("Press Ctrl+C to stop")
        scraper.setup_daily_schedule()

    elif choice == '3':
        scraper.export_to_csv()
        print("Data exported to 'insolvency_notices.csv'")

    else:
        print("Invalid choice. Running once...")
        scraper.run_daily_scrape()


if __name__ == "__main__":
    main()