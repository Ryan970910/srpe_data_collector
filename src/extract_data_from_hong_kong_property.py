import logging
import logging.config
import os
import traceback
import sys
import json
import subprocess
from web_data import PropertyAgencyWebDataConnector
from argparse import ArgumentParser
from utils import get_app_config
from utils import Notification
from providers import DatawhConnector, ScrapedProinfoHKP


parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--web_data_config", type=str, help="specify web data config file")

args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'hkp_web_data_logging.conf')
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

    with open(web_data_config_file, encoding='utf-8') as f:
        web_data_config = json.load(f)
        
    datawh_connector = DatawhConnector(db_config['database']['datawh'], db_config['library'], True, True)
    logger.info('Connect DB succeeds')
    
    centaline_connector = PropertyAgencyWebDataConnector(web_data_config, logger, datawh_connector)
    
    if centaline_connector.check_browser_available():
        result = centaline_connector.extract_data_hong_kong_property()
        if result:
            upload_result = datawh_connector.upload_scraped_prop_info(result, ScrapedProinfoHKP)

    logger.info('Main ends')