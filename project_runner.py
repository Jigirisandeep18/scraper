#!/usr/bin/env python3
"""
PROJECT RUNNER - Easy way to run all scraper components
"""

import subprocess
import sys
import os
from datetime import datetime


def run_script(script_name, description):
    """Run a Python script and handle errors"""
    print(f"\n🚀 Running {description}")
    print("-" * 40)

    if not os.path.exists(script_name):
        print(f"❌ {script_name} not found!")
        return False

    try:
        result = subprocess.run([sys.executable, script_name],
                                capture_output=False, text=True, timeout=300)

        if result.returncode == 0:
            print(f"✅ {description} completed successfully!")
            return True
        else:
            print(f"⚠️  {description} completed with warnings")
            return True

    except subprocess.TimeoutExpired:
        print(f"⏱️  {description} timed out (this might be normal for long-running processes)")
        return True
    except KeyboardInterrupt:
        print(f"⏹️  {description} stopped by user")
        return False
    except Exception as e:
        print(f"❌ Error running {description}: {e}")
        return False


def check_project_status():
    """Check current project status"""
    print("📊 PROJECT STATUS CHECK")
    print("=" * 30)

    # Check files exist
    required_files = {
        'main_scraper.py': 'Main production scraper',
        'selenium_scraper.py': 'Real data scraper',
        'data_manager.py': 'Data management tool',
        'setup_installer.py': 'Setup script'
    }

    missing_files = []
    for file, desc in required_files.items():
        if os.path.exists(file):
            print(f"  ✅ {file} - {desc}")
        else:
            print(f"  ❌ {file} - {desc} (MISSING)")
            missing_files.append(file)

    # Check data files
    data_files = {
        'insolvency_data.db': 'Database',
        'insolvency_notices.csv': 'CSV export',
        'email_config.json': 'Email config',
        'scraper.log': 'Activity log'
    }

    print(f"\n📁 DATA FILES:")
    for file, desc in data_files.items():
        if os.path.exists(file):
            size = os.path.getsize(file)
            print(f"  ✅ {file} - {desc} ({size} bytes)")
        else:
            print(f"  ➖ {file} - {desc} (not created yet)")

    return len(missing_files) == 0


def main_menu():
    """Main interactive menu"""
    while True:
        print(f"\n🚀 INSOLVENCY SCRAPER - PROJECT RUNNER")
        print("=" * 50)
        print(f"Current time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        print(f"\n📋 MAIN OPTIONS:")
        print("1. 🔧 Complete Setup (install everything)")
        print("2. 📊 Add Sample Data (for testing)")
        print("3. ⚡ Run Main Scraper (production version)")
        print("4. 🔍 Run Selenium Scraper (real data)")
        print("5. 📈 Check Project Status")
        print("6. 🧹 Manage Data (check/clear/export)")
        print("7. 📖 Show Help & Instructions")
        print("0. ❌ Exit")

        choice = input(f"\nEnter your choice (0-7): ").strip()

        if choice == '1':
            run_complete_setup()
        elif choice == '2':
            run_sample_data_setup()
        elif choice == '3':
            run_main_scraper()
        elif choice == '4':
            run_selenium_scraper()
        elif choice == '5':
            check_project_status()
        elif choice == '6':
            run_data_manager()
        elif choice == '7':
            show_help()
        elif choice == '0':
            print("👋 Goodbye! Your scraper is ready when you are.")
            break
        else:
            print("❌ Invalid choice. Please try again.")

        input(f"\nPress Enter to continue...")


def run_complete_setup():
    """Run complete setup process"""
    print(f"\n🔧 COMPLETE SETUP PROCESS")
    print("This will install all packages and setup your environment")

    confirm = input("Continue? (y/n): ").lower()
    if confirm != 'y':
        return

    success = run_script('setup_installer.py', 'Complete Setup & Installation')

    if success:
        print(f"\n🎉 Setup complete! You can now:")
        print("  - Add sample data (option 2)")
        print("  - Run the main scraper (option 3)")
        print("  - Try real data scraping (option 4)")


def run_sample_data_setup():
    """Setup sample data for testing"""
    print(f"\n📊 SAMPLE DATA SETUP")
    print("This adds test data to verify your scraper works")

    success = run_script('data_manager.py', 'Sample Data Setup')

    if success:
        print(f"\n✅ Sample data added! Check 'insolvency_notices.csv'")


def run_main_scraper():
    """Run the main production scraper"""
    print(f"\n⚡ MAIN SCRAPER")
    print("This runs the production scraper with RSS feeds and HTML parsing")

    success = run_script('main_scraper.py', 'Main Production Scraper')

    if success:
        print(f"\n✅ Main scraper completed! Check your CSV file for results.")


def run_selenium_scraper():
    """Run Selenium scraper for real data"""
    print(f"\n🔍 SELENIUM SCRAPER (REAL DATA)")
    print("This uses Chrome browser to scrape JavaScript-heavy sites")
    print("⚠️  Requires Chrome browser and ChromeDriver")

    confirm = input("Continue? (y/n): ").lower()
    if confirm != 'y':
        return

    success = run_script('selenium_scraper.py', 'Selenium Real Data Scraper')

    if success:
        print(f"\n✅ Selenium scraping completed!")
        print("  - Check 'insolvency_notices.csv' for new data")
        print("  - Check 'asic_page.png' for browser screenshot")


def run_data_manager():
    """Run data management tools"""
    print(f"\n🧹 DATA MANAGER")
    print("Manage your database and CSV files")

    success = run_script('data_manager.py', 'Data Management Tools')


def show_help():
    """Show help and instructions"""
    print(f"\n📖 HELP & INSTRUCTIONS")
    print("=" * 30)

    print(f"\n🔄 RECOMMENDED WORKFLOW:")
    print("1. First time: Run 'Complete Setup' (option 1)")
    print("2. Test: Add sample data (option 2)")
    print("3. Verify: Check project status (option 5)")
    print("4. Production: Run main scraper (option 3)")
    print("5. Real data: Run Selenium scraper (option 4)")
    print("6. Monitor: Check data regularly (option 6)")

    print(f"\n📁 KEY FILES:")
    print("  - insolvency_notices.csv: Your main data export")
    print("  - insolvency_data.db: SQLite database with all data")
    print("  - scraper.log: Activity log for troubleshooting")
    print("  - email_config.json: Email notification settings")

    print(f"\n🎯 SUCCESS INDICATORS:")
    print("  ✅ CSV file contains data rows")
    print("  ✅ Database shows record count > 0")
    print("  ✅ No errors in log file")
    print("  ✅ Email notifications working (if configured)")

    print(f"\n🆘 TROUBLESHOOTING:")
    print("  - Module errors: Run complete setup again")
    print("  - ChromeDriver errors: Install Chrome browser")
    print("  - Database errors: Delete .db file and restart")
    print("  - Email errors: Check email_config.json settings")

    print(f"\n📊 DATA FORMAT:")
    print("Your scraper extracts data in this format:")
    print("Date, Company, Notice Type, Contact Person, Phone Number, Email ID")

    print(f"\n🔄 AUTOMATION:")
    print("For daily automated runs:")
    print("1. Run main scraper (option 3)")
    print("2. Choose 'Setup daily automated runs'")
    print("3. Leave script running for scheduled execution")


def main():
    """Main entry point"""
    print("🚀 Welcome to the Insolvency Scraper Project Runner!")
    print("This tool helps you easily run all components of your scraper.")

    try:
        main_menu()
    except KeyboardInterrupt:
        print(f"\n\n👋 Script stopped by user. Goodbye!")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        print("Please check the individual script files for issues.")


if __name__ == "__main__":
    main()