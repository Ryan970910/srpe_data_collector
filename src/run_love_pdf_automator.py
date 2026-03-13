import logging
import logging.config
import os
import traceback
import sys
import json
from pathlib import Path
from collecter import LovePdfAutomator
from argparse import ArgumentParser
from utils import get_app_config
from providers import DatawhConnector
import shutil
import re


parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--web_data_config", type=str, help="specify web data config file")

args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'love_pdf_converter_logging.conf')
    logging.config.fileConfig(log_file)
    logger = logging.getLogger(__name__)
    logger.info('Main starts')
    
    web_data_config_file = 'web_data_config.json'
    if args.web_data_config is not None:
        web_data_config_file = args.web_data_config
        
    logger.info('Get App Config')
    app_config_file = args.app_config_file    
    
    config_path = os.path.join(os.getcwd(), 'src', 'config')
    db_config, smtp_config, log_config_file = get_app_config(config_path, app_config_file)

    web_data_config_file = os.path.join(app_path, 'src', 'config', web_data_config_file)
    if not os.path.exists(web_data_config_file):
        logger.info(
            f"Web data config file {web_data_config_file} doesn't exist. Program exit.")
        sys.exit()

    with open(web_data_config_file, encoding='utf-8-sig') as f:
        web_data_config = json.load(f)
        
    datawh_connector = DatawhConnector(db_config['database']['datawh'], db_config['library'], True, True)
    logger.info('Connect DB succeeds')
    
    rc_connector = LovePdfAutomator(web_data_config, logger, datawh_connector)

    if rc_connector.check_browser_available():
        result = rc_connector.open_love_pdf()
        if result:
            for file in result:
                dev_id = Path(file.get('remark_path')).parent.parent.name
                target_name = file.get('file_name') + '.xlsx'
                new_target_name = dev_id + '_' + target_name
                remark_path = file.get('remark_path')
                download_excel_file = str(Path.home() / "Downloads") + '/' + target_name
                
                if os.path.exists(os.path.join(remark_path,target_name)):
                    logger.warning(f'{target_name} has already been processed. Skipped')
                else:
                    try:
                        shutil.move(Path(download_excel_file).rename(Path(download_excel_file).with_name(new_target_name)),remark_path)
                    except:
                        pass

    rc_connector.close_selemium()            
    logger.info('Main ends')