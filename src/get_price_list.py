
import logging
import logging.config
import os
import traceback
import sys
import json
import subprocess

from web_data import FirstHandResidSaleConnector
from argparse import ArgumentParser
from utils import create_process_params, get_app_config
from providers import DatawhConnector

parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--web_data_config", type=str, help="specify web data config file")

args = parser.parse_args()

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'web_data_logging.conf')
    logging.config.fileConfig(log_file)
    logger = logging.getLogger(__name__)
    logger.info('Main starts')

    win_process_id = os.getpid()
    logger.info('Program id = {}, User Id = {}'.format(win_process_id, os.getlogin()))

    app_config_file = args.app_config_file
    
    config_path = os.path.join(os.getcwd(), 'src', 'config')
    db_config, smtp_config, log_config_file = get_app_config(config_path, app_config_file)

    web_data_config_file = 'web_data_config.json'
    if args.web_data_config is not None:
        web_data_config_file = args.web_data_config

    logger.info('Get App Config')

    web_data_config_file = os.path.join(app_path, 'src', 'config', web_data_config_file)
    if not os.path.exists(web_data_config_file):
        logger.info(
            f"Web data config file {web_data_config_file} doesn't exist. Program exit.")
        sys.exit()

    with open(web_data_config_file) as f:
        web_data_config = json.load(f)
        
    datawh_connector = DatawhConnector(db_config['database']['datawh'], db_config['library'], True, True)
    logger.info('Connect DB succeeds')
        
    try:
        first_hand_connector = FirstHandResidSaleConnector(web_data_config, logger, datawh_connector)
        if first_hand_connector.check_browser_available():
            first_hand_connector.download_price_list_from_dev_bldg_search()
        
        else:
            logger.info('Web Browser {first_hand_connector.browser_name} is not available in existing path. Please install or check configuration file.')            
    except Exception as err:
        err_msg = err
        err_traceback = traceback.format_exc()
        logger.error(f'__main__:Error: {err_msg}')
        logger.error(f'__main__:Traceback: {err_traceback}')        