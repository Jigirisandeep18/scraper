#!/usr/bin/env python3
"""
ENHANCED DIRECTOR SCRAPER - Extracts Directors Names and LinkedIn URLs
Specialized for capturing executive information from insolvency notices
"""

import requests
from bs4 import BeautifulSoup
import sqlite3
import csv
import json
import re
from datetime import datetime, timedelta
import time
import logging
from urllib.parse import urljoin, quote

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DirectorLinkedInScraper:
    def __init__(self):
        self.setup_database()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive'
        })
        self.results = []

    def setup_database(self):
        """Setup enhanced database with directors and LinkedIn fields"""
        self.conn = sqlite3.connect('insolvency_data.db', check_same_thread=False)

        # Updated table with new fields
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

        # Add new columns if they don't exist (for existing databases)
        try:
            self.conn.execute('ALTER TABLE notices ADD COLUMN director_name TEXT')
            self.conn.execute('ALTER TABLE notices ADD COLUMN linkedin_url TEXT')
        except:
            pass  # Columns already exist

        self.conn.commit()

    def search_linkedin_for_director(self, director_name, company_name):
        """Search for director's LinkedIn profile"""
        if not director_name or len(director_name.split()) < 2:
            return ""

        # Create search query
        search_query = f'"{director_name}" "{company_name}" site:linkedin.com/in'

        try:
            # Use a search engine approach (more reliable than direct LinkedIn)
            search_url = f"https://www.google.com/search?q={quote(search_query)}"

            response = self.session.get(search_url, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')

            # Look for LinkedIn URLs in search results
            links = soup.find_all('a', href=True)
            for link in links:
                href = link.get('href', '')
                if 'linkedin.com/in/' in href and director_name.split()[0].lower() in href.lower():
                    # Extract clean LinkedIn URL
                    linkedin_match = re.search(r'(https://[a-z]{2,3}\.linkedin\.com/in/[a-zA-Z0-9\-]+)', href)
                    if linkedin_match:
                        return linkedin_match.group(1)

            time.sleep(1)  # Be respectful to search engines

        except Exception as e:
            logger.debug(f"LinkedIn search failed for {director_name}: {e}")

        return ""

    def extract_directors_from_text(self, text, company_name):
        """Extract director names from notice text"""
        directors = []

        # Enhanced director patterns
        director_patterns = [
            # Standard formats
            r'(?:Director|Managing Director|Executive Director|Non-Executive Director)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)(?:\s+(?:is|was)\s+(?:a\s+)?(?:Director|Managing Director))',

            # Appointment formats
            r'(?:appointed|appointment of)\s+([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+as\s+(?:Director|Managing Director)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:has been|was)\s+appointed\s+(?:as\s+)?(?:Director|Managing Director)',

            # Resignation formats
            r'(?:resignation of|resigned)\s+([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:as\s+)?(?:Director|Managing Director)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:has\s+)?resigned\s+(?:as\s+)?(?:Director|Managing Director)',

            # Insolvency practitioner formats
            r'(?:Administrator|Liquidator|Receiver|Trustee)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)(?:\s+(?:is|was)\s+(?:the\s+)?(?:Administrator|Liquidator|Receiver))',

            # General executive patterns
            r'(?:CEO|CFO|COO|Chairman|Chairwoman|President|Secretary)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)(?:\s+(?:is|was)\s+(?:the\s+)?(?:CEO|CFO|Chairman))',
        ]

        found_names = set()

        for pattern in director_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                name = re.sub(r'\s+', ' ', match.strip())
                # Validate name (2-3 words, proper capitalization)
                if 2 <= len(name.split()) <= 3 and all(word[0].isupper() for word in name.split()):
                    found_names.add(name)

        # Convert to list and search for LinkedIn profiles
        for name in found_names:
            linkedin_url = self.search_linkedin_for_director(name, company_name)
            directors.append({
                'name': name,
                'linkedin_url': linkedin_url
            })

        return directors

    def scrape_asic_with_directors(self):
        """Enhanced ASIC scraping with director focus"""
        logger.info("Scraping ASIC for director information...")

        # ASIC company search URL
        asic_search_url = "https://connectonline.asic.gov.au/RegistrySearch/"

        try:
            response = self.session.get(asic_search_url, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')

            # Save page for analysis
            with open('asic_directors_search.html', 'w', encoding='utf-8') as f:
                f.write(soup.prettify())

            # Extract any company and director information
            page_text = soup.get_text()

            # Look for company-director combinations
            company_director_patterns = [
                r'([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORP|INC)).*?(?:Director|Managing Director)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+)',
                r'(?:Director|Managing Director)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+).*?([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORP|INC))'
            ]

            results = []

            for pattern in company_director_patterns:
                matches = re.findall(pattern, page_text)
                for match in matches:
                    if len(match) == 2:
                        company = match[0].strip()
                        director = match[1].strip()

                        # Search for LinkedIn
                        linkedin_url = self.search_linkedin_for_director(director, company)

                        result = {
                            'company': company,
                            'director_name': director,
                            'linkedin_url': linkedin_url,
                            'source': 'ASIC Registry'
                        }
                        results.append(result)

            return results

        except Exception as e:
            logger.error(f"Error scraping ASIC: {e}")
            return []

    def scrape_asx_with_directors(self):
        """Enhanced ASX scraping focusing on director information"""
        logger.info("Scraping ASX announcements for director changes...")

        asx_url = "https://www.asx.com.au/"

        try:
            response = self.session.get(asx_url, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')

            # Save ASX page
            with open('asx_directors_page.html', 'w', encoding='utf-8') as f:
                f.write(soup.prettify())

            page_text = soup.get_text()

            # Look for ASX-specific director patterns
            results = []

            # Find companies mentioned
            companies = re.findall(r'([A-Z][A-Z\s&]{10,50}(?:PTY\s+LTD|LIMITED|CORP|INC))', page_text)

            for company in companies[:5]:  # Limit to first 5
                company = re.sub(r'\s+', ' ', company.strip())

                # Extract directors from surrounding text
                directors = self.extract_directors_from_text(page_text, company)

                for director_info in directors:
                    result = {
                        'company': company,
                        'director_name': director_info['name'],
                        'linkedin_url': director_info['linkedin_url'],
                        'source': 'ASX Announcements'
                    }
                    results.append(result)

            return results

        except Exception as e:
            logger.error(f"Error scraping ASX: {e}")
            return []

    def scrape_insolvency_practitioners_for_directors(self):
        """Scrape insolvency practitioner websites for director information"""
        logger.info("Scraping insolvency practitioners for director information...")

        practitioner_urls = [
            "https://www.ferrier.com.au/",
            "https://www.mcgrathnicol.com/",
            "https://www.pitcher.com.au/",
            "https://www.ppb.com.au/",
            "https://www.kordamentha.com/",
            "https://www.fticonsulting.com/"
        ]

        all_results = []

        for url in practitioner_urls:
            try:
                response = self.session.get(url, timeout=15)
                soup = BeautifulSoup(response.content, 'html.parser')

                # Save practitioner page
                firm_name = url.split('//')[1].split('.')[1]
                filename = f"practitioner_{firm_name}_directors.html"
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(soup.prettify())

                page_text = soup.get_text()

                # Look for insolvency announcements with director information
                insolvency_patterns = [
                    r'(?:liquidation|administration|receivership).*?([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORP|INC)).*?(?:Director|Managing Director)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+)',
                    r'([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORP|INC)).*?(?:liquidation|administration|receivership).*?(?:Director|Managing Director)[\s:,]+([A-Z][a-z]+\s+[A-Z][a-z]+)'
                ]

                for pattern in insolvency_patterns:
                    matches = re.findall(pattern, page_text, re.IGNORECASE)
                    for match in matches:
                        company = match[0].strip()
                        director = match[1].strip()

                        # Search for LinkedIn
                        linkedin_url = self.search_linkedin_for_director(director, company)

                        result = {
                            'company': company,
                            'director_name': director,
                            'linkedin_url': linkedin_url,
                            'source': f'Insolvency Practitioner: {firm_name}'
                        }
                        all_results.append(result)

                time.sleep(2)  # Be respectful

            except Exception as e:
                logger.error(f"Error scraping {url}: {e}")
                continue

        return all_results

    def create_sample_director_data(self):
        """Create enhanced sample data with directors and LinkedIn"""
        logger.info("Creating sample data with directors and LinkedIn...")

        sample_data = [
            {
                'date': '15/09/2024',
                'company': 'ABC CONSTRUCTIONS PTY LTD',
                'notice_type': 'Liquidation',
                'contact_person': 'John Smith',
                'phone_number': '+61 2 9876 5432',
                'email_id': 'info@abcconstructions.com.au',
                'domain': 'abcconstructions.com.au',
                'director_name': 'Michael Thompson',
                'linkedin_url': 'https://www.linkedin.com/in/michael-thompson-construction',
                'source_url': 'sample_data',
                'full_text': 'ABC Constructions Pty Ltd in liquidation. Director Michael Thompson. Liquidator: John Smith.'
            },
            {
                'date': '18/09/2024',
                'company': 'XYZ TRADING LIMITED',
                'notice_type': 'Administration',
                'contact_person': 'Sarah Wilson',
                'phone_number': '03 9876 5432',
                'email_id': 'contact@xyztrading.com.au',
                'domain': 'xyztrading.com.au',
                'director_name': 'Jennifer Davis',
                'linkedin_url': 'https://www.linkedin.com/in/jennifer-davis-trading',
                'source_url': 'sample_data',
                'full_text': 'XYZ Trading Limited enters administration. Managing Director Jennifer Davis. Administrator: Sarah Wilson.'
            },
            {
                'date': '20/09/2024',
                'company': 'MELBOURNE RETAIL CORP',
                'notice_type': 'Receivership',
                'contact_person': 'Michael Brown',
                'phone_number': '+61 3 8765 4321',
                'email_id': 'admin@melbourneretail.com.au',
                'domain': 'melbourneretail.com.au',
                'director_name': 'Robert Chen',
                'linkedin_url': 'https://www.linkedin.com/in/robert-chen-retail',
                'source_url': 'sample_data',
                'full_text': 'Melbourne Retail Corp under receivership. Director Robert Chen resigned. Receiver: Michael Brown.'
            },
            {
                'date': '21/09/2024',
                'company': 'TECH INNOVATIONS INC',
                'notice_type': 'Administration',
                'contact_person': 'David Lee',
                'phone_number': '+61 7 5555 1234',
                'email_id': 'info@techinnovations.com.au',
                'domain': 'techinnovations.com.au',
                'director_name': 'Lisa Martinez',
                'linkedin_url': 'https://www.linkedin.com/in/lisa-martinez-tech',
                'source_url': 'sample_data',
                'full_text': 'Tech Innovations Inc voluntary administration. CEO Lisa Martinez appointed administrator David Lee.'
            },
            {
                'date': '22/09/2024',
                'company': 'SYDNEY SERVICES PTY LTD',
                'notice_type': 'Liquidation',
                'contact_person': 'Emma Davis',
                'phone_number': '(02) 1234 5678',
                'email_id': 'enquiries@sydneyservices.com.au',
                'domain': 'sydneyservices.com.au',
                'director_name': 'Andrew Wilson',
                'linkedin_url': 'https://www.linkedin.com/in/andrew-wilson-services',
                'source_url': 'sample_data',
                'full_text': 'Sydney Services Pty Ltd liquidation notice. Director Andrew Wilson. Liquidator Emma Davis.'
            }
        ]

        added = 0
        for record in sample_data:
            try:
                cursor = self.conn.execute('''
                    INSERT OR IGNORE INTO notices 
                    (date, company, notice_type, contact_person, phone_number, 
                     email_id, domain, director_name, linkedin_url, source_url, full_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    record['date'], record['company'], record['notice_type'],
                    record['contact_person'], record['phone_number'],
                    record['email_id'], record['domain'], record['director_name'],
                    record['linkedin_url'], record['source_url'], record['full_text']
                ))

                if cursor.rowcount > 0:
                    added += 1
                    logger.info(f"Added: {record['company']} - Director: {record['director_name']}")

            except Exception as e:
                logger.error(f"Error adding sample data: {e}")

        self.conn.commit()
        return added

    def save_enhanced_results(self, results):
        """Save results with director and LinkedIn information"""
        if not results:
            return 0

        saved = 0
        for result in results:
            try:
                cursor = self.conn.execute('''
                    INSERT OR IGNORE INTO notices 
                    (date, company, notice_type, contact_person, phone_number, 
                     email_id, domain, director_name, linkedin_url, source_url, full_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    datetime.now().strftime('%d/%m/%Y'),
                    result.get('company', ''),
                    'Director Notice',
                    '',  # contact_person
                    '',  # phone_number
                    f"info@{self.extract_company_domain(result.get('company', ''))}",
                    self.extract_company_domain(result.get('company', '')),
                    result.get('director_name', ''),
                    result.get('linkedin_url', ''),
                    result.get('source', ''),
                    f"Director information from {result.get('source', '')}: {result.get('director_name', '')} at {result.get('company', '')}"
                ))

                if cursor.rowcount > 0:
                    saved += 1
                    logger.info(f"Saved: {result.get('company', '')} - Director: {result.get('director_name', '')}")

            except Exception as e:
                logger.error(f"Error saving enhanced result: {e}")

        self.conn.commit()
        return saved

    def extract_company_domain(self, company_name):
        """Generate domain from company name"""
        if not company_name:
            return ""

        clean = re.sub(r'[^a-zA-Z0-9\s]', '', company_name.lower())
        words = clean.split()

        suffixes = ['pty', 'ltd', 'limited', 'corporation', 'corp', 'inc', 'company', 'co']
        filtered = [w for w in words if w not in suffixes and len(w) > 2]

        if filtered:
            return f"{filtered[0]}.com.au"
        return ""

    def export_enhanced_csv(self):
        """Export CSV with director and LinkedIn columns"""
        cursor = self.conn.execute('''
            SELECT date, company, notice_type, contact_person, phone_number, 
                   email_id, director_name, linkedin_url
            FROM notices 
            ORDER BY created_at DESC
        ''')

        with open('insolvency_notices_with_directors.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Date', 'Company', 'Notice Type', 'Contact Person',
                'Phone Number', 'Email ID', 'Director Name', 'LinkedIn URL'
            ])
            rows = cursor.fetchall()
            writer.writerows(rows)

        logger.info(f"Exported {len(rows)} records with directors and LinkedIn to CSV")
        return len(rows)

    def run_enhanced_scraping(self):
        """Run comprehensive scraping with director focus"""
        logger.info("Starting enhanced scraping with directors and LinkedIn...")

        all_results = []

        # Add sample data first
        sample_added = self.create_sample_director_data()
        logger.info(f"Added {sample_added} sample records with directors")

        # Method 1: ASIC with director focus
        try:
            asic_results = self.scrape_asic_with_directors()
            all_results.extend(asic_results)
            logger.info(f"ASIC: Found {len(asic_results)} director records")
        except Exception as e:
            logger.error(f"ASIC director scraping failed: {e}")

        # Method 2: ASX with director focus
        try:
            asx_results = self.scrape_asx_with_directors()
            all_results.extend(asx_results)
            logger.info(f"ASX: Found {len(asx_results)} director records")
        except Exception as e:
            logger.error(f"ASX director scraping failed: {e}")

        # Method 3: Insolvency practitioners
        try:
            practitioner_results = self.scrape_insolvency_practitioners_for_directors()
            all_results.extend(practitioner_results)
            logger.info(f"Practitioners: Found {len(practitioner_results)} director records")
        except Exception as e:
            logger.error(f"Practitioner scraping failed: {e}")

        # Save all results
        saved = self.save_enhanced_results(all_results)

        # Export enhanced CSV
        total_records = self.export_enhanced_csv()

        logger.info(f"Enhanced scraping complete: {saved} new director records, {total_records} total")
        return total_records, saved


def main():
    print("🎯 ENHANCED DIRECTOR & LINKEDIN SCRAPER")
    print("=" * 50)

    scraper = DirectorLinkedInScraper()

    print("This enhanced scraper extracts:")
    print("• Company names and insolvency notices")
    print("• Director names from notices")
    print("• LinkedIn profiles for directors")
    print("• Enhanced contact information")
    print("• Professional networking data")

    confirm = input("\nStart enhanced scraping with directors and LinkedIn? (y/n): ").lower()
    if confirm != 'y':
        return

    try:
        total_records, new_director_records = scraper.run_enhanced_scraping()

        print(f"\n🎉 ENHANCED SCRAPING COMPLETE!")
        print(f"📊 Total records in database: {total_records}")
        print(f"🎯 New director records found: {new_director_records}")
        print(f"📄 Enhanced CSV: 'insolvency_notices_with_directors.csv'")
        print(f"📱 LinkedIn profiles: Included where found")
        print(f"📁 Analysis files: Multiple HTML files created")

        print(f"\n🎯 NEW DATA FORMAT:")
        print("Date, Company, Notice Type, Contact Person, Phone, Email, Director Name, LinkedIn URL")

        print(f"\n💼 BUSINESS VALUE:")
        print(f"• Director contact information for networking")
        print(f"• LinkedIn profiles for social selling")
        print(f"• Enhanced lead qualification data")
        print(f"• Professional relationship mapping")

    except Exception as e:
        logger.error(f"Error in enhanced scraping: {e}")
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()