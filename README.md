## Project Purpose

This project scrapes and collects **property transaction data** from Hong Kong's official **Sales of First-hand Residential Properties Electronic Platform (SRPE)** — the centralized database maintained by the Sales of First-hand Residential Properties Authority (SRPA).

The goal is to make first-hand residential property transaction records (e.g., sales brochures, price lists, registers of transactions) more accessible for analysis, research, monitoring market trends, or personal use.

**Important notes:**
- This is for **educational/research/non-commercial purposes only**.
- Always respect the platform's terms of use, rate limits, and Hong Kong regulations on data scraping.
- The data is public but subject to the Residential Properties (First-hand Sales) Ordinance.

## How It Works

The scraper automates the process of navigating the SRPE website, extracting relevant transaction information, cleaning the data, and storing it in a structured format.

### Technologies Used
- **Python** — core scripting language
- **Selenium** — browser automation for handling dynamic/JavaScript-heavy pages
- **SQL** (via SQLite / PostgreSQL / etc.) — structured storage and querying of scraped data

### Workflow Overview (example)
1. Launch a headless browser with Selenium
2. Navigate to SRPE[](https://www.srpe.gov.hk/) and select developments or search criteria
3. Extract transaction registers, prices, dates, etc.
4. Parse and clean the data
5. Insert into SQL database for easy querying/analysis
6. (Optional) Export to CSV/JSON for further use
