
import logging
import logging.config
import os
import traceback
import sys
import json
import subprocess
import copy

from web_data import FirstHandResidSaleConnector
from argparse import ArgumentParser
from utils import get_app_config , create_process_params
from utils import Notification
from providers import DatawhConnector, SrpeBatch
from providers import JOB_TYPE_BY_PERIOD, JOB_DESC_DOWNLOAD_SRPE_DOC, REC_STATUS_COMPLETE, REC_STATUS_ERROR
from datetime import datetime, timedelta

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
        
    notification = Notification(smtp_config, logger)        
    try:
        first_hand_connector = FirstHandResidSaleConnector(web_data_config, logger, datawh_connector, notification)
        if first_hand_connector.check_browser_available():
            job_params_dict = copy.deepcopy(web_data_config['website']['srpe_documents']['search_params_by_dev_name'])
            for item in job_params_dict:
                # temp remove for dev_name to avoid error in saving to batch successfully and fix it later
                item['dev_names'] = []
                item['dev_names_2'] = []                
            job_params = json.dumps(job_params_dict)
            srpe_batch_id = datawh_connector.create_srpe_batch_id(JOB_TYPE_BY_PERIOD, JOB_DESC_DOWNLOAD_SRPE_DOC, job_params )

            email_start_time, start_time = datetime.now(), datetime.now()
            # start_time = datetime.now() - timedelta(days=1)
            # start_time = datetime(2024, 1, 15, 18, 33, 50, 974837)
            # email_content = first_hand_connector.send_email_for_updated_sales_docs(start_time)
            result = first_hand_connector.download_sales_doc_by_dev_name(srpe_batch_id)        
            start_time = result['process_start_time'] - timedelta(minutes=5)
            datawh_connector.update_srpe_batch_status(srpe_batch_id, 'finished', REC_STATUS_COMPLETE)                    
            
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
                if 'pl_pdf_to_excel' in web_data_config['process']:
                    # used in run_reg_transparser_v2.py
                    # args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_id": f'[{srpe_batch_id}]'}
                    # used in run_parse_srpe_documents.py
                    args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_ids": f'{srpe_batch_id}'}
                    logger.info(f"{web_data_config['process']['pl_pdf_to_excel']}")
                    path, execute = create_process_params(web_data_config['process']['pl_pdf_to_excel'], args)
                    logger.info(f'Change program path to {path}')
                    os.chdir(path)
                    display_execute = [f'"{x}"' if " " in x else x for x in execute]
                    logger.info(f'Start to Run {" ".join(display_execute)}')
                    process = subprocess.Popen(execute, shell=True)
                    process.wait()                                    
                    logger.info(f'Complete to Run {" ".join(display_execute)}')
                   
            email_content = first_hand_connector.send_email_for_updated_sales_docs(srpe_batch_id, start_time, email_start_time, 'search_params_by_dev_name', email_list='transactions')
     
            if email_content is not None:
                email_file_name = os.path.join(first_hand_connector.download_path, f'email_{email_start_time.strftime("%Y%m%d_%H%M%S")}.html')
                with open(email_file_name, "w", encoding='UTF-8') as file:
                    file.write(email_content)
                
        else:
            logger.info('Web Browser {first_hand_connector.browser_name} is not available in existing path. Please install or check configuration file.')            
    except Exception as err:
        err_msg = err
        err_traceback = traceback.format_exc()
        logger.error(f'__main__:Error: {err_msg}')
        logger.error(f'__main__:Traceback: {err_traceback}')        
        if srpe_batch_id is not None:
            item = {"srpe_batch_id": srpe_batch_id, "status": REC_STATUS_ERROR, "error_msg": "error: {err_msg} \ntraceback: {err_traceback}"}
            datawh_connector.create_and_update_objects([item], SrpeBatch)
        
    first_hand_connector = None
    datawh_connector = None
    logger.info('Main ends')        