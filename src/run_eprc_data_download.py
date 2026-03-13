import asyncio
import glob
import pandas as pd
import logging
import logging.config
import fitz
from pdf2image import convert_from_path
import os
import sys
import json
import time
from  eprc_data import DownloadEPRCData, EPRCBuyerNameExtraction
from providers import DatawhConnector
from argparse import ArgumentParser
from utils import get_app_config
from itertools import product
from datetime import datetime

parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--eprc_data_config", type=str, help="specify eprc data config file")

args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'eprc_data_download_logging.conf')
    logging.config.fileConfig(log_file)
    logger = logging.getLogger(__name__)
    logger.info('Main starts')

    eprc_data_config_file = args.eprc_data_config
    if eprc_data_config_file is None:
        eprc_data_config_file = 'eprc_data_config.json'
    
    eprc_data_config_file = os.path.join(app_path, 'src', 'config', eprc_data_config_file)
    if not os.path.exists(eprc_data_config_file):
        logger.info(
            f"EPRC data config file {eprc_data_config_file} doesn't exist. Program exit.")
        sys.exit()

    with open(eprc_data_config_file, encoding='utf-8') as f:
        eprc_data_config = json.load(f)
    
    logger.info('Get App Config')
    app_config_file = args.app_config_file    

    config_path = os.path.join(os.getcwd(), 'src', 'config')
    db_config, smtp_config, log_config_file = get_app_config(config_path, app_config_file)

    datawh_connector = DatawhConnector(db_config['database']['import_db_pip'], db_config['library'], True, True)
    
    historical_pngs_path = os.path.join(os.getcwd(), 'src', 'eprc_data', 'historical_pngs.json')
    
    district_list = ['New Territories', 'Hong Kong', 'Kowloon']
    language_list = ['English']
    nature_list = ['ALL ASP']
    download_date = datetime.now().strftime("%d_%m_%Y")
    # new_runner = EPRCBuyerNameExtraction(None,datawh_connector)
    # result = new_runner.name_guess_each_buyer(datawh_connector,eprc_data_config)
  
    for language, nature, district in product(language_list, nature_list, district_list):
        full_buyer_info_pdf_download_path = None
        full_buyer_info_excel_download_path = None
        
        full_buyer_info_pdf_download_path = os.path.join(eprc_data_config['buyer_info_pdf_download_path'], district, language, nature, download_date)
        os.makedirs(full_buyer_info_pdf_download_path, exist_ok=True)
        
        full_buyer_info_excel_download_path = os.path.join(eprc_data_config['buyer_info_excel_download_path'], district, nature, download_date)
        os.makedirs(full_buyer_info_excel_download_path, exist_ok=True)
        
        eprc_data_config['system_download_path'] = os.path.join(os.path.expanduser('~'), 'Downloads')
        
        data_runner = DownloadEPRCData(full_buyer_info_pdf_download_path, 
                                full_buyer_info_excel_download_path,
                                eprc_data_config['system_download_path']
                                )
        try:
        #     logger.info(f"Start downloading pdf data for {district}, {language}, {nature}")
        #     runner = data_runner.start_download_data(district, language, nature, historical_pngs_path, eprc_data_config['buyer_info_png_output_path'])
        #     if runner:
        #         logger.info(f"Downloaded pdf data for {district}, {language}, {nature}")
        #     else:
        #         logger.info(f"No data for {district}, {language}, {nature}")

            # pdf_files = glob.glob(f"{full_buyer_info_pdf_download_path}/**/*.pdf", recursive=True)
            # for pdf_file in pdf_files:
            #     pdf_document = fitz.open(pdf_file)
            #     pdf_file_name = os.path.splitext(os.path.basename(pdf_file))[0]
                
            #     desired_dpi = 600
            #     scale_factor = desired_dpi / 72.0  # PDFs use 72 DPI by default
            #     results_list = []
            #     for page_num in range(len(pdf_document)):
            #         page = pdf_document.load_page(page_num)  # Load the page
            #         matrix = fitz.Matrix(scale_factor, scale_factor)
            #         pix = page.get_pixmap(matrix=matrix)  # Render the page as an image
            #         image_path = f"{full_buyer_info_pdf_download_path}\\{pdf_file_name}_page_{page_num + 1}.png"  # Save the rendered page as a temporary image
            #         pix.save(image_path)

            runner = True 
            if runner:
                extraction_runner = EPRCBuyerNameExtraction(full_buyer_info_excel_download_path,datawh_connector)
                if language == 'English':
                    result = extraction_runner.extract_buyer_name_english(full_buyer_info_pdf_download_path,historical_pngs_path,datawh_connector)
                # elif language == 'Chinese':
                #     result = extraction_runner.extract_buyer_name_chinese(full_buyer_info_pdf_download_path,historical_pngs_path,datawh_connector)
            # time.sleep(60)
                

        except Exception as e:
            logger.error(e)
            logger.error("Stack trace:", exc_info=True)
            sys.exit()


    


    