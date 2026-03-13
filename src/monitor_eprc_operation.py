import sys
from datetime import datetime, timedelta
from itertools import product
import os
import time

district_list = ['New Territories', 'Hong Kong', 'Kowllon']
language_list = ['English', 'Chinese']
nature_list = ['ALL ASP']
download_date = datetime.now().strftime("%d_%m_%Y")
today = datetime.now().date()
days_since_monday = today.weekday()
monday = today - timedelta(days=days_since_monday)
start_date = (monday - timedelta(days=10)).strftime("%d/%m/%Y")
end_date = (monday - timedelta(days=4)).strftime("%d/%m/%Y")
start_date = start_date.replace('/', '_')
end_date = end_date.replace('/', '_')
main_folder_path = r'G://DataToOperation//1st buyer name//EPRC Reports_New//download_pdf'
captured_regions_png_file_name = '_captured_region.png'
captured_regions_txt_file_name = '_captured_region.txt'

for language, nature, district in product(language_list, nature_list, district_list):
    searching_path = os.path.join(main_folder_path, district, language, nature, download_date)
    captured_regions_date_range_png_file_name = start_date + 'to' + end_date + '_' + district + '_' + nature + '_' + language + captured_regions_png_file_name
    captured_regions_date_range_txt_file_name = start_date + 'to' + end_date + '_' + district + '_' + nature + '_' + language + captured_regions_txt_file_name
    pdf_file_date_range_file_name = start_date + 'to' + end_date + '_' + district + '_' + nature + '_' + language
    pdf_file_path_check = os.path.join(main_folder_path, district, language, nature, download_date,pdf_file_date_range_file_name)
    captured_region_png_path = os.path.join(main_folder_path, district, language, nature, download_date, captured_regions_date_range_png_file_name)
    if os.path.exists(captured_region_png_path):
        pdf_count = len([f for f in os.listdir(searching_path) if f.lower().endswith(".pdf")])
        captured_region_txt_path = os.path.join(main_folder_path, district, language, nature, download_date, captured_regions_date_range_txt_file_name)
        with open(captured_region_txt_path, "r") as f:
            num_of_pages = f.read()
            while num_of_pages + 1 != pdf_count:
                for i in range(int(num_of_pages)+1):
                    pdf_file_path_check_page = pdf_file_path_check + "_" + str(i) + ".pdf"
                    time.sleep(10)
                    if os.path.exists(pdf_file_path_check_page):
                        print(f"File: {pdf_file_path_check_page} is here!")
                    else: 
                        print(f"Opps! File: {pdf_file_path_check_page} is missing!")
                        sys.exit(1)
            print(f"Great Job! All {pdf_count} pdf files have been downloaded!")
            