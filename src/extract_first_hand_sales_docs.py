
import logging
import logging.config
import os
import traceback
import sys
import json
import subprocess

from web_data import FirstHandResidSaleConnector
from argparse import ArgumentParser
from utils import get_app_config ,create_process_params
from utils import Notification
from providers import DatawhConnector, SrpeBatch
from providers import JOB_TYPE_BY_PERIOD, JOB_DESC_DOWNLOAD_SRPE_DOC, REC_STATUS_COMPLETE, REC_STATUS_ERROR, DOC_TYPE_TRANSACTIONS, DOC_TYPE_PRICE_LIST, DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST
from datetime import datetime, timedelta

parser = ArgumentParser(description='Folder Monitor Parameters')
parser.add_argument("--app_config_file", type=str, default="app_config.json", help="App Config File Name")
parser.add_argument("--web_data_config", type=str, help="specify web data config file")
parser.add_argument("--dev_id", type=int, default=None, help="Development id in srpe.gov.hk")
parser.add_argument("--pid", type=int, default=None, help="pid in SHKP Club dataware house")

args = parser.parse_args()

def run_parser_process(srpe_batch_id, param_doc_type, web_data_config, datawh_connector:DatawhConnector):

    if param_doc_type == DOC_TYPE_TRANSACTIONS:
        if 'process' in web_data_config:
            if 'rt_run_suspend' in web_data_config['process']:
                # used in run_reg_transparser_v2.py
                # args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_id": f'[{srpe_batch_id}]'}
                # used in run_parse_srpe_documents.py
                parser_enabled_flags = ['1', '2', 'S', 'Y']
                for parser_enabled in parser_enabled_flags:
                    args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_ids": f'{srpe_batch_id}', "parser_enabled": parser_enabled}
                    logger.info(f"{web_data_config['process']['rt_run_suspend']}")
                    path, execute = create_process_params(web_data_config['process']['rt_run_suspend'], args)
                    logger.info(f'Change program path to {path}')
                    os.chdir(path)
                    display_execute = [f'"{x}"' if " " in x else x for x in execute]
                    logger.info(f'Start to Run {" ".join(display_execute)}')
                    process = subprocess.Popen(execute, shell=True)
                    process.wait()                                    
                    logger.info(f'Complete to Run {" ".join(display_execute)}')                    
    elif param_doc_type == DOC_TYPE_PRICE_LIST:
        if 'pl_pdf_to_excel' in web_data_config['process']:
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
    elif param_doc_type in [DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST]:
        if 'process' in web_data_config:
            if 'sb_parser' in web_data_config['process']:
                sb_recs = datawh_connector.get_sales_brochure_by_batch_id(srpe_batch_id)
                # add other para here
                for args in sb_recs:
                    args['input_path'] = os.path.join(web_data_config['website']['srpe_documents']['document_path'], str(args['dev_id']), DOC_TYPE_SALES_BROCHURE)
                    args['output_path'] = os.path.join(args['input_path'], 'xls')
                    path, execute = create_process_params(web_data_config['process']['sb_parser'], args)
                    logger.info(f'Change program path to {path}')
                    os.chdir(path)
                    display_execute = [f'"{x}"' if " " in x else x for x in execute]
                    logger.info(f'Start to Run {" ".join(display_execute)}')
                    process = subprocess.Popen(execute, shell=True)
                    process.wait()                                    
                    logger.info(f'Complete to Run {" ".join(display_execute)}')                  
    

if __name__ == '__main__':
    app_path = os.getcwd()

    startup_folder = os.path.join(os.getcwd(), 'src')
    log_file = os.path.join(startup_folder, 'config', 'web_data_logging.conf')
    logging.config.fileConfig(log_file)
    logger = logging.getLogger(__name__)
    logger.info('Main starts')
    logger.info(f'args = {args}')

    win_process_id = os.getpid()
    logger.info('Program id = {}, User Id = {}'.format(win_process_id, os.getlogin()))

    web_data_config_file = 'web_data_config.json'
    if args.web_data_config is not None:
        web_data_config_file = args.web_data_config

    logger.info('Get App Config')
    app_config_file = args.app_config_file    
    dev_id = args.dev_id
    pid = args.pid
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

    if dev_id is None and pid is not None:
        dev_id = datawh_connector.get_pid_by_dev_id(pid=pid)
        if (dev_id is None) and (pid is not None):
            logger.warning(f'No dev_id for pid({pid}) is retrieved. Program exit.')
            sys.exit()
            
    # testing code to run subprocess
    # srpe_batch_id = '2,3'
    # if 'process' in web_data_config:
    #     print ('here 1')
    #     if 'pl_pdf_to_excel' in web_data_config['process']:
    #         print ('here 2')
    #         args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_id": f'[{srpe_batch_id}]'}
    #         path, execute = create_process_params(web_data_config['process']['pl_pdf_to_excel'], args)
    #         os.chdir(path)
    #         logger.info(f'Start to Run {" ".join(execute)}')
    #         process = subprocess.Popen(execute, shell=True)
    #         process.wait()     
        
    # sys.exit()  
    
    srpe_batch_id = None                              
    notification = Notification(smtp_config, logger)        
    try:
        first_hand_connector = FirstHandResidSaleConnector(web_data_config, logger, datawh_connector, notification)
        # testing code to run email notification
        # for debug purpose
        # srpe_batch_id, email_list = 410, DOC_TYPE_PRICE_LIST
        # start_time = datetime.now() - timedelta(days=1)
        # start_time = datetime(2024, 1, 15, 18, 33, 50, 974837)
        # email_content = first_hand_connector.send_email_for_updated_sales_docs(srpe_batch_id, start_time, email_start_time, email_list=email_list)
        # if email_content is not None:
        #     email_file_name = os.path.join(first_hand_connector.download_path, f'email_{email_start_time.strftime("%Y%m%d_%H%M%S")}.html')
        #     with open(email_file_name, "w", encoding='UTF-8') as file:
        #         file.write(email_content)
        # sys.exit()
        
        if first_hand_connector.check_browser_available():
            email_start_time, start_time = datetime.now(), datetime.now()

            if (dev_id is not None) or (pid is not None):
                job_params_dict = {}
                job_params_dict['dev_id'] = dev_id
                job_params = json.dumps(job_params_dict)
                srpe_batch_id = datawh_connector.create_srpe_batch_id(JOB_TYPE_BY_PERIOD, JOB_DESC_DOWNLOAD_SRPE_DOC, job_params )
                result = first_hand_connector.download_sales_doc_by_dev_id(srpe_batch_id, dev_id)
            else:                
                job_params = json.dumps(web_data_config['website']['srpe_documents']['search_params_by_day'])
                srpe_batch_id = datawh_connector.create_srpe_batch_id(JOB_TYPE_BY_PERIOD, JOB_DESC_DOWNLOAD_SRPE_DOC, job_params )

                email_list = DOC_TYPE_PRICE_LIST
                param_doc_type = DOC_TYPE_PRICE_LIST
                for param in web_data_config['website']['srpe_documents']['search_params_by_day']:
                    if param['enabled']:
                        email_list = param['doc_type']
                        param_doc_type  = param['doc_type']
                        break
                                
                if param_doc_type in [DOC_TYPE_SALES_BROCHURE_LATEST]:
                    result = first_hand_connector.download_sales_brochure_latest_date(srpe_batch_id)
                else:
                    result = first_hand_connector.download_sales_doc(srpe_batch_id)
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
            
            if dev_id is None:
                if 'process' in web_data_config:
                    if not (param_doc_type in [DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST]):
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
                    else:
                        logger.info('Sales Brochure will implement afterwards')                
                    
            # update folder list index page
            first_hand_connector.generate_folder_index_page(web_data_config['website']['srpe_documents']['document_path'])
                    
            if dev_id is not None:
                rs_doc_ids = datawh_connector.get_doc_ids_by_batch_id(srpe_batch_id)
                for rec in rs_doc_ids:
                    if rec['doc_type'] == DOC_TYPE_SALES_BROCHURE:
                        email_content = first_hand_connector.send_email_for_updated_sales_brochure(rec['srpe_batch_id'], start_time, email_start_time, email_list=rec['doc_type'])                            
                    elif rec['doc_type'] in [DOC_TYPE_TRANSACTIONS, DOC_TYPE_PRICE_LIST]:
                        email_content = first_hand_connector.send_email_for_updated_sales_docs(rec['srpe_batch_id'], start_time, email_start_time, email_list=rec['doc_type'], param_doc_type_selected=rec['doc_type'])                            

                logger.info(f'Start process by dev_id({dev_id})')                                                            
                for rec in rs_doc_ids:
                    logger.info(f'Start processing record: {rec}')                                                            
                    run_parser_process(rec['srpe_batch_id'], rec['doc_type'], web_data_config, datawh_connector)
                    logger.info(f'Complete processing record: {rec}')                                                            
                logger.info(f'Complete process by dev_id({dev_id})')                    
            else:                
                if param_doc_type in [DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST]:
                    email_content = first_hand_connector.send_email_for_updated_sales_brochure(srpe_batch_id, start_time, email_start_time, email_list=email_list)    
                else:                
                    email_content = first_hand_connector.send_email_for_updated_sales_docs(srpe_batch_id, start_time, email_start_time, email_list=email_list)
                    
                if email_content is not None:
                    email_file_name = os.path.join(first_hand_connector.download_path, f'email_{email_start_time.strftime("%Y%m%d_%H%M%S")}.html')
                    with open(email_file_name, "w", encoding='UTF-8') as file:
                        file.write(email_content)

                if param_doc_type == DOC_TYPE_TRANSACTIONS:
                    if 'process' in web_data_config:
                        if 'rt_run_suspend' in web_data_config['process']:
                            # used in run_reg_transparser_v2.py
                            # args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_id": f'[{srpe_batch_id}]'}
                            # used in run_parse_srpe_documents.py
                            parser_enabled_flags = ['1', '2', 'S']
                            for parser_enabled in parser_enabled_flags:
                                args = {'pdf_root_path': web_data_config['website']['srpe_documents']['document_path'], "batch_ids": f'{srpe_batch_id}', "parser_enabled": parser_enabled}
                                logger.info(f"{web_data_config['process']['rt_run_suspend']}")
                                path, execute = create_process_params(web_data_config['process']['rt_run_suspend'], args)
                                logger.info(f'Change program path to {path}')
                                os.chdir(path)
                                display_execute = [f'"{x}"' if " " in x else x for x in execute]
                                logger.info(f'Start to Run {" ".join(display_execute)}')
                                process = subprocess.Popen(execute, shell=True)
                                process.wait()                                    
                                logger.info(f'Complete to Run {" ".join(display_execute)}')                    
                elif param_doc_type in [DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST]:
                    if 'process' in web_data_config:
                        if 'sb_parser' in web_data_config['process']:
                            sb_recs = datawh_connector.get_sales_brochure_by_batch_id(srpe_batch_id)
                            # add other para here
                            for args in sb_recs:
                                args['input_path'] = os.path.join(web_data_config['website']['srpe_documents']['document_path'], str(args['dev_id']), DOC_TYPE_SALES_BROCHURE)
                                args['output_path'] = os.path.join(args['input_path'], 'xls')
                                # for field in ['input_path', 'output_path', 'sales_manager']:
                                #     args[field] = f'"{args[field]}"'
                                path, execute = create_process_params(web_data_config['process']['sb_parser'], args)
                                logger.info(f'Change program path to {path}')
                                os.chdir(path)
                                display_execute = [f'"{x}"' if " " in x else x for x in execute]
                                logger.info(f'Start to Run {" ".join(display_execute)}')
                                process = subprocess.Popen(execute, shell=True)
                                process.wait()                                    
                                logger.info(f'Complete to Run {" ".join(display_execute)}')                  
                
        else:
            logger.info('Web Browser {first_hand_connector.browser_name} is not available in existing path. Please install or check configuration file.')            
    except Exception as err:
        err_msg = err
        err_traceback = traceback.format_exc()
        logger.error(f'__main__:Error: {err_msg}')
        logger.error(f'__main__:Traceback: {err_traceback}')        
        if srpe_batch_id is not None:
            item = {"srpe_batch_id": srpe_batch_id, "status": REC_STATUS_ERROR, "error_msg": f"error: {err_msg} \ntraceback: {err_traceback}"}
            datawh_connector.create_and_update_objects([item], SrpeBatch)
            
    first_hand_connector = None
    datawh_connector = None
    logger.info('Main ends')        