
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

    with open(web_data_config_file) as f:
        web_data_config = json.load(f)
        
    datawh_connector = DatawhConnector(db_config['database']['datawh'], db_config['library'], True, True)
    logger.info('Connect DB succeeds')
                
    try:
        first_hand_connector = FirstHandResidSaleConnector(web_data_config, logger, datawh_connector)
        # for debugging purpose
        # if True:
        #     first_hand_connector.download_path_reg_tran = r"C:\projects\development\repos\shkp-club-internal\reg-trans-entry-automator\pdf\test_case"
        if first_hand_connector.check_browser_available():
            first_hand_connector.download_reg_of_trans_pdf()
            logger.info('*************************')
            logger.info('*****               *****')
            logger.info('***** Download ends *****')
            logger.info('*****               *****')
            logger.info('*************************')
            logger.info('')
            logger.info('*****************************************')
            logger.info('*****                               *****')
            logger.info('***** Start to convert pdf to excel *****')
            logger.info('*****                               *****')
            logger.info('*****************************************')
            
            if 'process' in web_data_config:
                if 'pdf_to_excel' in web_data_config['process']:
                    preview_path = os.path.join(first_hand_connector.download_path_reg_tran, "preview")
                    args = {'pdf_path': first_hand_connector.download_path_reg_tran, "parser_path": preview_path}
                    path, execute = create_process_params(web_data_config['process']['pdf_to_excel'], args)
                    os.chdir(path)
                    process = subprocess.Popen(execute, shell=True)
                    process.wait()
        else:
            logger.info('Web Browser {first_hand_connector.browser_name} is not available in existing path. Please install or check configuration file.')            
    except Exception as err:
        err_msg = err
        err_traceback = traceback.format_exc()
        logger.error(f'__main__:Error: {err_msg}')
        logger.error(f'__main__:Traceback: {err_traceback}')


    logger.info('************************')
    logger.info('*****              *****')
    logger.info('***** Process ends *****')
    logger.info('*****              *****')
    logger.info('************************')

                        
