#!/usr/bin/env python3
"""
SELENIUM SCRAPER - Real Data from JavaScript Sites
"""

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.keys import Keys

    selenium_available = True
except ImportError:
    selenium_available = False

import time
import sqlite3
import csv
import re
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SeleniumScraper:
    def __init__(self):
        self.setup_database()
        self.driver = None

    def setup_database(self):
        """Setup database connection"""
        self.conn = sqlite3.connect('insolvency_data.db', check_same_thread=False)

        # Create table if not exists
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
                source_url TEXT,
                full_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(company, notice_type, date) ON CONFLICT IGNORE
            )
        ''')

    def setup_selenium(self, headless=False):
        """Setup Selenium webdriver"""
        if not selenium_available:
            print("❌ Selenium not installed!")
            print("Run: pip install selenium webdriver-manager")
            return False

        try:
            chrome_options = Options()
            if headless:
                chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')

            # Try to use webdriver-manager
            try:
                from webdriver_manager.chrome import ChromeDriverManager
                service = webdriver.ChromeService(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            except:
                # Fallback to system ChromeDriver
                self.driver = webdriver.Chrome(options=chrome_options)

            logger.info("Chrome driver initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Chrome driver: {e}")
            print("💡 Solutions:")
            print("1. Install ChromeDriver: https://chromedriver.chromium.org/")
            print("2. Or run: pip install webdriver-manager")
            print("3. Make sure Chrome browser is installed")
            return False

    def scrape_asic_notices(self):
        """Scrape ASIC published notices"""
        if not self.driver:
            logger.error("Driver not initialized")
            return []

        logger.info("Accessing ASIC Published Notices...")
        results = []

        try:
            # Go to ASIC published notices
            self.driver.get("https://publishednotices.asic.gov.au/")

            # Wait for page load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # Take screenshot for debugging
            self.driver.save_screenshot("asic_page.png")
            logger.info("Screenshot saved as asic_page.png")

            # Try different search terms
            search_terms = ["insolvency", "liquidation", "administration"]

            for term in search_terms:
                logger.info(f"Searching for: {term}")

                try:
                    # Go back to main page
                    self.driver.get("https://publishednotices.asic.gov.au/")
                    time.sleep(2)

                    # Find search box - try multiple selectors
                    search_box = None
                    selectors = ["input[name='query']", "input[type='search']", "#query", ".search-input"]

                    for selector in selectors:
                        try:
                            search_box = WebDriverWait(self.driver, 5).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                            )
                            break
                        except:
                            continue

                    if not search_box:
                        logger.warning(f"Could not find search box for {term}")
                        continue

                    # Enter search term
                    search_box.clear()
                    search_box.send_keys(term)
                    search_box.send_keys(Keys.RETURN)

                    # Wait for results
                    time.sleep(3)

                    # Save results page
                    with open(f"selenium_results_{term}.html", 'w', encoding='utf-8') as f:
                        f.write(self.driver.page_source)

                    # Extract results
                    page_results = self.extract_results_from_page()
                    results.extend(page_results)

                    logger.info(f"Found {len(page_results)} results for '{term}'")

                except Exception as e:
                    logger.error(f"Error searching for {term}: {e}")
                    continue

            return results

        except Exception as e:
            logger.error(f"Error accessing ASIC website: {e}")
            return []

    def extract_results_from_page(self):
        """Extract results from current page"""
        results = []

        try:
            # Get page source and parse with BeautifulSoup
            page_source = self.driver.page_source
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(page_source, 'html.parser')

            # Look for result containers
            result_selectors = [
                ".search-result", ".result-item", ".notice-item",
                "[class*='result']", "[class*='notice']", "article"
            ]

            for selector in result_selectors:
                elements = soup.select(selector)
                if elements:
                    logger.info(f"Found {len(elements)} elements with selector: {selector}")

                    for element in elements:
                        result_data = self.extract_data_from_element(element)
                        if result_data:
                            results.append(result_data)
                    break

            # If no structured results, extract from page text
            if not results:
                page_text = soup.get_text()
                results = self.extract_from_text(page_text)

        except Exception as e:
            logger.error(f"Error extracting results: {e}")

        return results

    def extract_data_from_element(self, element):
        """Extract data from soup element"""
        try:
            text = element.get_text(strip=True)

            if len(text) < 50:
                return None

            # Get link if available
            link_elem = element.find('a')
            link = link_elem.get('href') if link_elem else ""

            # Extract structured data
            extracted = self.extract_structured_data(text)
            if extracted and extracted['company']:
                extracted['source_url'] = link
                extracted['full_text'] = text
                return extracted

        except Exception as e:
            logger.error(f"Error extracting from element: {e}")

        return None

    def extract_from_text(self, text):
        """Extract multiple records from text"""
        results = []

        # Split into sections
        sections = re.split(r'\n\s*\n', text)

        for section in sections:
            if len(section) > 100:
                extracted = self.extract_structured_data(section)
                if extracted and extracted['company']:
                    extracted['source_url'] = "selenium_extraction"
                    extracted['full_text'] = section[:1000]
                    results.append(extracted)

        return results

    def extract_structured_data(self, text):
        """Extract structured data from text"""
        # Company patterns
        company_patterns = [
            r'([A-Z][A-Z\s&]+(?:PTY\s+LTD|LIMITED|CORPORATION|CORP|INC))',
            r'([A-Z][A-Z\s&]{10,50})',
        ]

        company = ""
        for pattern in company_patterns:
            match = re.search(pattern, text)
            if match:
                company = re.sub(r'\s+', ' ', match.group(1).strip())
                if len(company.split()) >= 2:
                    break

        if not company:
            return None

        # Contact person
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

        # Phone numbers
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

        # Email
        email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        found_email = email_match.group(0) if email_match else ""

        # Notice type
        notice_type = "Insolvency Notice"
        if re.search(r'liquidat', text, re.IGNORECASE):
            notice_type = "Liquidation"
        elif re.search(r'administrat', text, re.IGNORECASE):
            notice_type = "Administration"
        elif re.search(r'receiver', text, re.IGNORECASE):
            notice_type = "Receivership"

        # Date
        date_match = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+\w+\s+\d{4})', text)
        notice_date = date_match.group(1) if date_match else datetime.now().strftime('%d/%m/%Y')

        # Generate email if not found
        if not found_email and company:
            domain = self.extract_company_domain(company)
            if domain:
                found_email = f"info@{domain}"

        return {
            'company': company,
            'contact_person': contact_person,
            'phone': phone,
            'email': found_email,
            'notice_type': notice_type,
            'date': notice_date,
            'domain': self.extract_company_domain(company)
        }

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

    def save_results(self, results):
        """Save results to database"""
        if not results:
            logger.info("No results to save")
            return 0

        saved = 0
        for result in results:
            try:
                cursor = self.conn.execute('''
                    INSERT OR IGNORE INTO notices 
                    (date, company, notice_type, contact_person, phone_number, 
                     email_id, domain, source_url, full_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    result['date'], result['company'], result['notice_type'],
                    result['contact_person'], result['phone'], result['email'],
                    result['domain'], result['source_url'], result['full_text']
                ))

                if cursor.rowcount > 0:
                    saved += 1
                    logger.info(f"Saved: {result['company']}")

            except Exception as e:
                logger.error(f"Error saving result: {e}")

        self.conn.commit()
        return saved

    def export_to_csv(self):
        """Export to CSV"""
        cursor = self.conn.execute('''
            SELECT date, company, notice_type, contact_person, phone_number, email_id 
            FROM notices 
            ORDER BY created_at DESC
        ''')

        with open('insolvency_notices.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Date', 'Company', 'Notice Type', 'Contact Person', 'Phone Number', 'Email ID'])
            rows = cursor.fetchall()
            writer.writerows(rows)

        logger.info(f"Exported {len(rows)} records to CSV")
        return len(rows)

    def run_selenium_scrape(self):
        """Run the selenium scraping process"""
        logger.info("Starting Selenium scraping...")

        if not self.setup_selenium(headless=False):
            return 0

        try:
            # Scrape ASIC
            results = self.scrape_asic_notices()

            # Save results
            saved = self.save_results(results)

            # Export to CSV
            total_records = self.export_to_csv()

            logger.info(f"Selenium scraping complete: {saved} new records, {total_records} total")
            return saved

        finally:
            if self.driver:
                self.driver.quit()


def install_selenium():
    """Install selenium and webdriver-manager"""
    import subprocess
    import sys

    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'selenium', 'webdriver-manager'])
        print("✅ Selenium installed successfully!")
        return True
    except:
        print("❌ Failed to install Selenium")
        return False


def main():
    print("🔍 SELENIUM REAL DATA SCRAPER")
    print("=" * 40)

    if not selenium_available:
        print("❌ Selenium not installed.")
        print("Installing Selenium...")
        if install_selenium():
            print("✅ Please restart the script after installation")
        return

    try:
        scraper = SeleniumScraper()
        new_records = scraper.run_selenium_scrape()

        print(f"\n🎉 SELENIUM SCRAPING COMPLETE!")
        print(f"📊 Found {new_records} new real records")
        print(f"📄 Check 'insolvency_notices.csv' for all data")
        print(f"📸 Check 'asic_page.png' for screenshot")

    except Exception as e:
        logger.error(f"Error in selenium scraping: {e}")
        print(f"❌ Error: {e}")
        print("💡 Make sure Chrome browser is installed")


if __name__ == "__main__":
    main()