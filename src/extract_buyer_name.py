import logging
import logging.config
import os
import traceback
import sys
import json
import subprocess
from  eprc_data import EPRCBuyerNameExtraction
from argparse import ArgumentParser
from utils import get_app_config


parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--eprc_data_config", type=str, help="specify eprc data config file")

args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'eprc_data_extraction_logging.conf')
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
    
    data_runner = EPRCBuyerNameExtraction(eprc_data_config['buyer_info_pdf_path'], eprc_data_config['buyer_info_output_path'])
    data_runner.extract_buyer_name()