#!/usr/bin/env python3
"""
DATA MANAGER - Check data and add samples for testing
"""

import sqlite3
import csv
import json
import os
from datetime import datetime, timedelta


class DataManager:
    def __init__(self):
        self.db_path = 'insolvency_data.db'
        self.csv_path = 'insolvency_notices.csv'

    def check_database(self):
        """Check what's in the database"""
        if not os.path.exists(self.db_path):
            print("❌ Database doesn't exist yet")
            return 0

        conn = sqlite3.connect(self.db_path)

        # Check notices table
        cursor = conn.execute("SELECT COUNT(*) FROM notices")
        count = cursor.fetchone()[0]

        print(f"📊 Database contains {count} notices")

        if count > 0:
            print("\n📋 Sample records:")
            cursor = conn.execute(
                "SELECT company, notice_type, contact_person, phone_number, email_id FROM notices LIMIT 5")
            for i, row in enumerate(cursor.fetchall(), 1):
                print(f"  {i}. {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]}")

        # Check scrape log
        cursor = conn.execute("SELECT * FROM scrape_log ORDER BY created_at DESC LIMIT 3")
        logs = cursor.fetchall()

        if logs:
            print(f"\n📈 Recent scraping sessions:")
            for log in logs:
                print(f"  {log[1]}: {log[2]} found, {log[3]} new ({log[4]})")

        conn.close()
        return count

    def check_csv(self):
        """Check CSV file"""
        if not os.path.exists(self.csv_path):
            print("❌ CSV file doesn't exist yet")
            return 0

        with open(self.csv_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = list(reader)

        print(f"📄 CSV contains {len(rows) - 1} data rows (plus header)")

        if len(rows) > 1:
            print("\n📋 CSV sample:")
            print("  Header:", rows[0])
            for i, row in enumerate(rows[1:3], 1):  # First 3 data rows
                print(f"  Row {i}:", row)

        return len(rows) - 1

    def add_sample_data(self):
        """Add comprehensive sample insolvency records"""
        print("📝 Adding sample insolvency records...")

        sample_records = [
            {
                'date': '15/09/2024',
                'company': 'ABC CONSTRUCTIONS PTY LTD',
                'notice_type': 'Liquidation',
                'contact_person': 'John Smith',
                'phone_number': '+61 2 9876 5432',
                'email_id': 'info@abcconstructions.com.au',
                'domain': 'abcconstructions.com.au',
                'source_url': 'sample_data',
                'full_text': 'Notice of liquidation for ABC Constructions Pty Ltd. Liquidator: John Smith. Contact: +61 2 9876 5432'
            },
            {
                'date': '18/09/2024',
                'company': 'XYZ TRADING LIMITED',
                'notice_type': 'Administration',
                'contact_person': 'Sarah Wilson',
                'phone_number': '03 9876 5432',
                'email_id': 'contact@xyztrading.com.au',
                'domain': 'xyztrading.com.au',
                'source_url': 'sample_data',
                'full_text': 'Administrator appointed for XYZ Trading Limited. Administrator: Sarah Wilson. Phone: 03 9876 5432'
            },
            {
                'date': '20/09/2024',
                'company': 'MELBOURNE RETAIL CORP',
                'notice_type': 'Receivership',
                'contact_person': 'Michael Brown',
                'phone_number': '+61 3 8765 4321',
                'email_id': 'admin@melbourneretail.com.au',
                'domain': 'melbourneretail.com.au',
                'source_url': 'sample_data',
                'full_text': 'Receiver appointed to Melbourne Retail Corp. Receiver: Michael Brown. Contact: +61 3 8765 4321'
            },
            {
                'date': '21/09/2024',
                'company': 'SYDNEY SERVICES PTY LTD',
                'notice_type': 'Liquidation',
                'contact_person': 'Emma Davis',
                'phone_number': '(02) 1234 5678',
                'email_id': 'enquiries@sydneyservices.com.au',
                'domain': 'sydneyservices.com.au',
                'source_url': 'sample_data',
                'full_text': 'Liquidation notice for Sydney Services Pty Ltd. Liquidator Emma Davis can be contacted on (02) 1234 5678'
            },
            {
                'date': '19/09/2024',
                'company': 'TECH INNOVATIONS INC',
                'notice_type': 'Administration',
                'contact_person': 'David Lee',
                'phone_number': '+61 7 5555 1234',
                'email_id': 'info@techinnovations.com.au',
                'domain': 'techinnovations.com.au',
                'source_url': 'sample_data',
                'full_text': 'Tech Innovations Inc enters voluntary administration. Administrator David Lee, phone +61 7 5555 1234'
            },
            {
                'date': '22/09/2024',
                'company': 'BRISBANE LOGISTICS PTY LTD',
                'notice_type': 'Liquidation',
                'contact_person': 'Lisa Thompson',
                'phone_number': '07 3333 2222',
                'email_id': 'office@brisbanelogistics.com.au',
                'domain': 'brisbanelogistics.com.au',
                'source_url': 'sample_data',
                'full_text': 'Brisbane Logistics Pty Ltd in liquidation. Liquidator Lisa Thompson. Office: 07 3333 2222'
            },
            {
                'date': '17/09/2024',
                'company': 'PERTH MINING CORPORATION',
                'notice_type': 'Receivership',
                'contact_person': 'Robert Chen',
                'phone_number': '+61 8 9999 8888',
                'email_id': 'reception@perthmining.com.au',
                'domain': 'perthmining.com.au',
                'source_url': 'sample_data',
                'full_text': 'Perth Mining Corporation under receivership. Receiver Robert Chen appointed. Contact: +61 8 9999 8888'
            },
            {
                'date': '23/09/2024',
                'company': 'ADELAIDE HOSPITALITY GROUP',
                'notice_type': 'Administration',
                'contact_person': 'Jennifer Martinez',
                'phone_number': '08 7777 6666',
                'email_id': 'admin@adelaidehospitality.com.au',
                'domain': 'adelaidehospitality.com.au',
                'source_url': 'sample_data',
                'full_text': 'Adelaide Hospitality Group enters administration. Administrator Jennifer Martinez, phone 08 7777 6666'
            }
        ]

        conn = sqlite3.connect(self.db_path)

        # Create tables if they don't exist
        conn.execute('''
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

        added = 0

        for record in sample_records:
            try:
                cursor = conn.execute('''
                    INSERT OR IGNORE INTO notices 
                    (date, company, notice_type, contact_person, phone_number, 
                     email_id, domain, source_url, full_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    record['date'], record['company'], record['notice_type'],
                    record['contact_person'], record['phone_number'],
                    record['email_id'], record['domain'], record['source_url'],
                    record['full_text']
                ))

                if cursor.rowcount > 0:
                    added += 1
                    print(f"  ✅ Added: {record['company']}")

            except Exception as e:
                print(f"  ❌ Error adding {record['company']}: {e}")

        conn.commit()
        conn.close()

        print(f"📝 Added {added} sample records to database")
        return added

    def export_to_csv(self):
        """Export database to CSV"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute('''
            SELECT date, company, notice_type, contact_person, phone_number, email_id 
            FROM notices 
            ORDER BY created_at DESC
        ''')

        with open(self.csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Date', 'Company', 'Notice Type', 'Contact Person', 'Phone Number', 'Email ID'])
            rows = cursor.fetchall()
            writer.writerows(rows)

        conn.close()
        print(f"📄 Exported {len(rows)} records to {self.csv_path}")
        return len(rows)

    def clear_all_data(self):
        """Clear all data (for fresh start)"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("DELETE FROM notices")
            conn.execute("DELETE FROM scrape_log")
            conn.commit()
            conn.close()

            # Remove CSV if exists
            if os.path.exists(self.csv_path):
                os.remove(self.csv_path)

            print("🗑️ All data cleared successfully")
            return True
        except Exception as e:
            print(f"❌ Error clearing data: {e}")
            return False

    def get_statistics(self):
        """Get detailed statistics"""
        if not os.path.exists(self.db_path):
            return None

        conn = sqlite3.connect(self.db_path)

        stats = {}

        # Total records
        cursor = conn.execute("SELECT COUNT(*) FROM notices")
        stats['total_records'] = cursor.fetchone()[0]

        # By notice type
        cursor = conn.execute("SELECT notice_type, COUNT(*) FROM notices GROUP BY notice_type")
        stats['by_type'] = dict(cursor.fetchall())

        # Recent activity
        cursor = conn.execute(
            "SELECT DATE(created_at), COUNT(*) FROM notices GROUP BY DATE(created_at) ORDER BY DATE(created_at) DESC LIMIT 7")
        stats['daily_activity'] = dict(cursor.fetchall())

        # Companies with most notices
        cursor = conn.execute(
            "SELECT company, COUNT(*) FROM notices GROUP BY company HAVING COUNT(*) > 1 ORDER BY COUNT(*) DESC LIMIT 5")
        stats['top_companies'] = dict(cursor.fetchall())

        conn.close()
        return stats

    def full_check(self):
        """Run complete data check and setup"""
        print("🔍 COMPLETE DATA CHECK")
        print("=" * 40)

        # Check database
        db_count = self.check_database()

        # Check CSV
        csv_count = self.check_csv()

        # Get statistics
        stats = self.get_statistics()
        if stats:
            print(f"\n📈 STATISTICS:")
            print(f"  Total records: {stats['total_records']}")
            if stats['by_type']:
                print(f"  By type: {stats['by_type']}")

        # If no data, add samples
        if db_count == 0:
            print(f"\n💡 No data found. Adding sample records...")
            added = self.add_sample_data()

            if added > 0:
                print(f"🔄 Exporting to CSV...")
                self.export_to_csv()
                print(f"\n✅ SETUP COMPLETE!")
                print(f"📄 Check '{self.csv_path}' for sample data")
                print(f"🧪 Sample data shows exact format for real scraping")
        else:
            print(f"\n✅ Data check complete!")
            print(f"📊 Database: {db_count} records")
            print(f"📄 CSV: {csv_count} records")


def main():
    manager = DataManager()

    print("📋 DATA MANAGER")
    print("=" * 20)
    print("1. Check existing data")
    print("2. Add sample data")
    print("3. Export to CSV")
    print("4. Clear all data")
    print("5. Full check (recommended)")

    choice = input("\nEnter choice (1-5): ").strip()

    if choice == '1':
        manager.check_database()
        manager.check_csv()
    elif choice == '2':
        manager.add_sample_data()
        manager.export_to_csv()
    elif choice == '3':
        manager.export_to_csv()
    elif choice == '4':
        confirm = input("Are you sure? (yes/no): ").lower()
        if confirm == 'yes':
            manager.clear_all_data()
    else:
        manager.full_check()


if __name__ == "__main__":
    main()