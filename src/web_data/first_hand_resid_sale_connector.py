import logging
import pandas as pd
import numpy as np
import time
import re
import os
import sys
import traceback
import random
import shutil
import json
import copy
import urllib.parse
from pypdf import PdfReader
from typing import Dict
from logging import Logger
from bs4 import BeautifulSoup
from utils import backup_file, Notification, check_empty_str
from datetime import date, datetime, timedelta
from tenacity import retry, wait_fixed, stop_after_attempt, after_log
from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.firefox import GeckoDriverManager
from providers.srpe_orm import *
from providers import DatawhConnector

logger = logging.getLogger(__name__)

DELAY_TIME_TYPE_SHORT = 'short'
DELAY_TIME_TYPE_LONG  = 'long'

REGEX_MATCH_PROPERTY_NAME = r'\<span class=\"engFont\"\>(?P<name_eng>.*)\<\/span\>.*\<span class=\"hkscsFont\"\>(?P<name_chn>.*)<\/span\>'
REGEX_MATCH_DOWNLOAD_FILE_NAME = r'(?P<file_name>[0-9A-Z]*\.pdf)'
REGEX_MATCH_DOWNLOAD_PDF = r'href="(?P<link>.*\.pdf)"'
REGEX_MATCH_DEV_ID = r'devId=(?P<dev_id>\d+)'
URL_DEV = "selected_dev_newly_upload.htm?devId={dev_id}"

class FirstHandResidSaleConnector:
    def __init__(self, web_data_config: Dict, logger: Logger, datawh_connector: DatawhConnector, notification: Notification=None):
        self.driver = None
        # self.logger = logging.getLogger(__name__)
        self.logger = logger
        self.web_data_config = web_data_config
        self.datawh_connector = datawh_connector
        self.notification = notification
        self.browser_options = Options()
        self.browser_path = None
        self.browser_name = self.web_data_config['selenium']['driver'].lower()
        self.document_path = self.web_data_config['website']['srpe_documents']['document_path']       
        self.download_path = self.web_data_config['website']['srpe_documents']['download_path']['root'].format(
            download_time=datetime.now().strftime('%Y%m%d_%H%M%S'),
            user_login = os.getlogin()
        ) 
        
        self.__step_wait_time = self.web_data_config['selenium']['web_browser']['step_wait_time'] 
        self.__page_wait_time = self.web_data_config['selenium']['web_browser']['page_wait_time']        
        self.__page_max_wait_time = self.web_data_config['selenium']['web_browser']['page_max_wait_time']
        
        # determine after detect no of record
        self.download_path_reg_tran = 0
        
    def _pause_action(self, type):
        delay_time = random.uniform( 
                self.web_data_config['website']['srpe_documents'][f'{type}_action_delay_time']['from'],
                self.web_data_config['website']['srpe_documents'][f'{type}_action_delay_time']['to']
            )
        time.sleep(delay_time)
        
    def clean_file_name(self, value):
        return re.sub(r'[<>:"/\\|?*]', '-', value)        
        
    def check_elem(self, by, value, root_elem=None):
        elem_found, elem = False, None
        
        try:
            if root_elem is not None:
                elem = root_elem.find_element(by=by, value=value)
            else:                
                elem = self.driver.find_element(by=by, value=value)
            elem_found = True
        except NoSuchElementException as e:
            elem_found = False
    
        return elem_found, elem   
            
    def check_elems(self, by, values, root_elem=None):
        func_name = sys._getframe().f_code.co_name
        
        elem_found, elem = False, None         
        if not isinstance(values, list):
            values = [values]
            
        for value in values:
            elem_found, elem = self.check_elem(by, value, root_elem)
            if elem_found:
                return elem_found, elem
            
        return elem_found, elem
            
    def show_error(self, title, error_message):
        func_name = sys._getframe().f_code.co_name
        
        self.logger.error(error_message)
        # if self.error_dialog:
        #     res = dialog.show_message(title, error_message, dialog.BUTTON_TYPE_OK)
        #     self.logger.info(f"{func_name}: window close after click {res}")
        
    def reload_browser(self, handle_confirm_dialog=True):
        func_name = sys._getframe().f_code.co_name

        self.driver.execute_script("location.reload(true);")
        self.logger.info(f'{func_name}: call location reload of browser')                                                    
        
        if handle_confirm_dialog:            
            try:
                WebDriverWait(self.driver, self.web_data_config['selenium']['web_browser']['wait_dialog']).until(EC.alert_is_present())
                alert = self.driver.switch_to.alert
                if alert is not None:
                    alert.accept()
                    self.logger.info(f'{func_name}: Click Alert Dialog')
            except TimeoutException as err:
                self.logger.error(f'{func_name}: Error Happen During Click Alert Dialog!')                           
                self.logger.error(f'{func_name}: Error: {err}')
                self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
                                        
    def check_elems_and_click(self, by, values, root_elem=None):
        func_name = sys._getframe().f_code.co_name
        
        elem_found, elem = False, None
        for i in range (1, 4):
            elem_found, elem = self.check_elems(by, values, root_elem)
            if elem_found:
                try:
                    elem.click()
                    break
                except Exception as err:
                    err_msg = err
                    self.logger.error(f'{func_name}: Error: {err_msg} in click in {i} try. Retry next')
                    time.sleep(self.__page_max_wait_time)                                        
            else:
                self.logger.info(f"{func_name}: paths {values} cannot be found in {i} try. Retry next")
                time.sleep(self.__page_wait_time)    
                       
        return elem_found, elem     
            
    def check_elems_and_sendkeys(self, by, values, send_text, clear_text=False, wait_time=True, disable_info=False):
        func_name = sys._getframe().f_code.co_name
        elem_found, elem = False, None
        for i in range(1, 4):
            elem_found, elem = self.check_elems(by, values)
            if elem_found:
                break
            else:
                # set wait time to find element
                time.sleep(self.__step_wait_time * i)
                
        if elem_found:
            if clear_text:
                for _ in range(2):
                    elem.send_keys(Keys.CONTROL + 'a')
                    time.sleep(self.__step_wait_time)
                    elem.send_keys(Keys.DELETE)
                    time.sleep(self.__step_wait_time)
                time.sleep(self.__step_wait_time * 4)
            elem.send_keys(send_text)
            if wait_time:
                time.sleep(self.__step_wait_time)
            
            if not disable_info:    
                self.logger.info(f'elem {values} by {by} is filled by {send_text} by send keys')                                          
        else:            
            self.show_error(func_name, f'elem {values} by {by} cannot be found and send keys {send_text}')                                          
        return elem_found, elem            
                        

    def check_browser_available(self):
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            for path in self.web_data_config['selenium']['web_browser']['firefox']['paths']:
                self.browser_path = path.format(user_login=os.getlogin())
                if os.path.exists(self.browser_path):
                    return True
        
        return False            
        
    def open_selenium(self):
        func_name = sys._getframe().f_code.co_name

        os.makedirs(self.download_path, exist_ok=True)
        
        self.browser_options.set_preference("browser.download.folderList", 2)
        self.browser_options.set_preference("browser.download.dir", self.download_path)            
        
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            self.browser_options.binary_location = self.browser_path
            try:
                self.driver = webdriver.Firefox(options=self.browser_options)            
            except Exception as err:
                err_msg = err
                err_traceback = traceback.format_exc()
                self.logger.error(f'{func_name}: Error: {err_msg}')
                self.logger.error(f'{func_name}: Traceback: {err_traceback}')
                
                # install webdriver if not installed before
                self.logger.info(f'{func_name}: Try to install firefox driver')
                self.driver = webdriver.Firefox(options=self.browser_options, service=FirefoxService(GeckoDriverManager().install()))                
            
        
        self.driver.set_page_load_timeout(self.web_data_config['selenium']['web_browser']['timeout'])
        self.driver.set_window_size(
            self.web_data_config['selenium']['web_browser']['window']['width'], self.web_data_config['selenium']['web_browser']['window']['height'])

    def close_selemium(self):
        self.driver.close()
        self.driver.quit()
        
    @retry(wait=wait_fixed(5), 
        stop=stop_after_attempt(3),  
        after=after_log(logger, logging.INFO))        
    def get_page(self, url):
        func_name = sys._getframe().f_code.co_name

        try:
            return self.driver.get(url)
        except Exception as e:
            self.reload_url = True
            self.logger.info(f'{func_name}: Error for Retry URL {url}: {e.message}')
            raise e

    def extract_data_from_table(self, html_price_id, fields, formats=None, table_with_style=True):
        func_name = sys._getframe().f_code.co_name

        tables = []
        search_class_name = "searchResultTable" 
        elem_found_price, elem_price = self.check_elems(By.XPATH, f"//div[@id='{html_price_id}']")         
        if elem_found_price:
            elem_found, elem = self.check_elems(By.CLASS_NAME, search_class_name, elem_price)     
            if not elem_found:
                self.logger.error(f'html id {html_price_id} table class {search_class_name} is not found. Please check')
                return tables
            else:
                soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
                # Find the table element(s)
                tr_elems = soup.find_all('tr', style=table_with_style)
                
                max_len = len(tr_elems)
                for row_idx, tr in enumerate(tr_elems):
                    row = {}
                    for col_idx, cell in enumerate(tr.find_all('td')):
                        if col_idx == 0:
                            #get field and download content
                            elem_a = cell.find('a')
                            if elem_a is not None:
                                href = elem_a['href']
                                
                                match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, href)
                                if match is not None:
                                    pdf_file_name = match.group('file_name')
                                else:
                                    self.logger.error(f"{func_name}: cannot match file name in {href}")

                        span = cell.find('span')
                        field_name = fields[col_idx]
                        
                        field_value = span.text if span is not None and span.text.strip() != '' else None
                        if field_value is not None:
                            field_value = re.sub(r'\n', ' ', field_value).strip()
                        else:
                            # no span and extract directly                        
                            field_value = cell.text
                            
                        field_value = field_value.strip() if field_value is not None else None                            

                        row[f'{field_name}'] = field_value
                        elem_a = cell.find('a')
                        href = elem_a['href'] if elem_a else None
                        if (href):
                            row[f'{field_name}_href'] = href
                        
                    if formats is not None:
                        for key, value in formats.items():
                            try:
                                if value['type'] == 'datetime':
                                    if row[key] is not None:
                                        row[key] = datetime.strptime(row[key], value['format'])       
                            except Exception as err:
                                self.logger.error(f'{func_name}: Error: {err}')
                                self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')                                        
                        
                    tables.append(row)
                   
        return tables                                  

    def download_price_list_from_table(self, dev_id, dev_name):
        func_name = sys._getframe().f_code.co_name

        parent_window = self.driver.window_handles[0]
        
        elem_found_price, elem_price = self.check_elems(By.XPATH, "//div[@id='price']")         
        if elem_found_price:
            elem_found, elem = self.check_elems(By.XPATH, "(//table[@id='color_table0'])[1]")     
            # decode color table and download data
            if not elem_found:
                self.logger.debug(f'Price list of {dev_name} is not found. Please check')
                return
            soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
            # Find the table element(s)
            tr_elems = soup.find_all('tr', style=True)
            
            max_len = len(tr_elems)
            for row_idx, tr in enumerate(tr_elems):
                if not ((row_idx < 2) or row_idx > (max_len-2)):
                    continue
                pdf_file_name = None
                for col_idx, cell in enumerate(tr.find_all('td')):
                    # print(cell.text)
                    if col_idx == 0:
                        #get field and download content
                        elem_a = cell.find('a')
                        href = elem_a['href']
                        price_list_no = elem_a.text
                        
                        match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, href)
                        if match is not None:
                            pdf_file_name = match.group('file_name')
                        else:
                            self.logger.error(f"{func_name}: cannot match file name in {href}")
                        
                        # print(cell.text)            

                # using BeautifulSoup to detect no of row and serial no of price list
                xpath = f"//table[@id='color_table0']//tr[{row_idx+1}]//a"
                elem_found, link_elem = self.check_elem(by=By.XPATH, value=xpath)
                if elem_found:
                    link_elem.click()     
                    time.sleep(2)
                    
                    self._pause_action(DELAY_TIME_TYPE_SHORT)                        
                    for click_trial in range(0, 2):
                        downloaded_file = os.path.join(self.download_path, pdf_file_name)
                        # exit loop for click_trial = 1 for download complete if click_trial=0 
                        if os.path.exists(downloaded_file):
                            break
                        
                        self.logger.info(f'{func_name}: try click link again for {downloaded_file} for click {click_trial}')
                        link_elem.click()
                    
                    # close pdf download window and switch to parent window, Double short deplay
                    self._pause_action(DELAY_TIME_TYPE_SHORT)
                    
                    no_of_trials = 60
                    for trial in range(0, no_of_trials):
                        if os.path.exists(downloaded_file):
                            self.logger.info(f'{func_name}: downloaded file {downloaded_file} is complete.')
                            break
                        elif trial == (no_of_trials-1):
                            self.logger.error(f'{func_name}: Exit downloaded file {downloaded_file} after step {trial}')
                        else:
                            self.logger.error(f'{func_name}: downloaded file {downloaded_file} is not complete. Retry in step {trial}')
                            self._pause_action(self.__step_wait_time*1)                                          
                    
                    # define new file name for download                                        
                    pdf_prop_file_name = f'{dev_name}-{price_list_no}-{pdf_file_name}'
                    
                    # define directory for storage and create if not exists
                    download_dir = os.path.join(self.download_path, f'{dev_id}', DOC_TYPE_PRICE_LIST)
                    if not os.path.exists(download_dir):
                        os.makedirs(download_dir)
                        
                    downloaded_file_prop = os.path.join(download_dir, pdf_prop_file_name)
                    
                    if len(self.driver.window_handles) > 1:
                        child_window = self.driver.window_handles[1]
                        if parent_window != child_window:
                            self.driver.switch_to.window(child_window)
                            self.driver.close()
                            self.driver.switch_to.window(parent_window)      
                            self._pause_action(DELAY_TIME_TYPE_SHORT)                                          
                            
                            try:                                        
                                shutil.move(downloaded_file, downloaded_file_prop)
                                # add buffer time for copy to prevent from reading pdf failure
                                time.sleep(self.__step_wait_time)
                            except Exception as err:
                                self.logger.error(f'{func_name}: Error: {err}')
                                self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')                                        
                            
                            if not os.path.exists(downloaded_file_prop): 
                                self.logger.error(f'{func_name}: error to move file from {downloaded_file} to {downloaded_file_prop}')
                            else:                                                                                    
                                self.logger.debug(f'{func_name}: succeed to move file from {downloaded_file} to {downloaded_file_prop}')                                      
        
    def download_price_list_from_dev_bldg_search(self):      
        func_name = sys._getframe().f_code.co_name
        
        elem_found = False
        self.open_selenium()
        try:
        
            url = self.web_data_config['website']['price_list_from_dev_bldg_search']['url']
            self.get_page(url)
            
            parent_window = self.driver.window_handles[0]
            xpaths = (
                "//a[@title='Search for Residential Developments']//img",
                "//input[@name='agree']",
                "//input[@id='continueBtn']",                
                "//input[@id='name_of_development']",
                "//input[@id='submitBtn']"
                    )
            for xpath in xpaths:
                link_elem = self.driver.find_element(by=By.XPATH, value=xpath)
                try:
                    link_elem.click()
                except Exception as err:
                    self.logger.error(f'{func_name}: Error: {err}')
                                        
                self._pause_action(DELAY_TIME_TYPE_SHORT)
                
            for dev_name in self.web_data_config['website']['price_list_from_dev_bldg_search']['name_of_development']:
                elem_found, elem = False, None
                # clear search field first
                elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='resetBtn']")    
                time.sleep(2)
                elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='resetBtn']")    
                time.sleep(2)
                elem_found, elem = self.check_elems_and_sendkeys(By.XPATH, "//input[@id='dnbn_combo']", dev_name)
                time.sleep(self.__step_wait_time)
                elem_found_dummy, elem_dummy = self.check_elems_and_sendkeys(By.XPATH, "//input[@id='SearchBar_Input0']", ' ')
                # self.driver.execute_script("arguments[0].focus();", elem_dummy)
                self._pause_action(DELAY_TIME_TYPE_SHORT)
                if elem_found:
                    elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='submitBtn']")    
                    
                    if elem_found:
                        elem_found, elem = self.check_elems(By.XPATH, "//div[normalize-space()='Search Results']") 
                        if elem_found:
                            # decode table and click inside
                            # loop to click table row inside
                            elem_found, elem = self.check_elems(By.XPATH, "//table[@id='sort_table']")     
                            soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
                            tr_elems = soup.find_all('tr', style=True)
                            ptys_info = []
                            for tr in tr_elems:
                                for idx, cell in enumerate(tr.find_all('td')):
                                    if idx == 0:
                                        #get field and download content
                                        spans = cell.find_all('span')
                                        property_name = "_".join([name.text for name in spans if name.text is not None and name.text.strip() != ''])
                                        
                                        property_name = re.sub(r'[<>:"/\\|?*]', '-', property_name)
                                        link = cell.find('a')['href']
                                        
                                        # for span in spans:
                                        #     print(span.text)            
                                    elif idx == 1:
                                        spans = cell.find_all('span')
                                        if len(spans) > 0 and spans[0].text is not None and spans[0].text.strip() != "":
                                            property_name = "_".join([property_name, spans[0].text])

                                ptys_info += [(property_name, link)]
                                # print(property_name)
                                # print(link)                                
                            
                            
                            for index, info in enumerate(ptys_info):
                                # if index > 0:
                                    # time.sleep(self.__step_wait_time)
                                self.driver.execute_script("location.reload(true);")
                                self.logger.info(f'{func_name}: call location reload of browser')                                                    
                                
                                try:
                                    WebDriverWait(self.driver, self.web_data_config['selenium']['web_browser']['wait_dialog']).until(EC.alert_is_present())
                                    alert = self.driver.switch_to.alert
                                    alert.accept()
                                    self.logger.info(f'{func_name}: Click Alert Dialog')
                                except TimeoutException as err:
                                    self.logger.error(f'{func_name}: Error Happen During Click Alert Dialog!')                           
                                    self.logger.error(f'{func_name}: Error: {err}')
                                    self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
                                                            
                                time.sleep(1)
                                pty_url = "{}{}".format(
                                        self.web_data_config['website']['price_list_from_dev_bldg_search']['download_url_prefix'],
                                        info[1]
                                    )

                                self.get_page(pty_url)
                                time.sleep(1)
                                self.download_price_list_from_table(None, info[0])
                                time.sleep(1)                                
                                self.driver.back()
                            # back to the search page    
                            self.driver.back()                                
                            # print(ptys_info)

                        else:
                            elem_found, elem = self.check_elems(By.XPATH, "//div[@id='display2']//table[@id='sort_table']")
                            if not elem_found:
                                self.logger.error(f'Name of development "{dev_name}" cannot be searched or terminated . Please check')
                            else:                   
                                self. driver.execute_script("window.scrollTo(0, 1024);")                                             
                                soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
                                tr_elems = soup.find_all('tr')
                                
                                property_name, ptys_info = None, []
                                for tr in tr_elems:
                                    empty_row = True
                                    for idx, cell in enumerate(tr.find_all('td')):
                                        empty_row = False
                                        if idx == 0:
                                            #get field and download content
                                            spans = cell.find_all('span')
                                            property_name = "_".join([name.text for name in spans if name.text is not None and name.text.strip() != ''])
                                            property_name = re.sub(r'[<>:"/\\|?*]', '-', property_name)
                                            
                                            # for span in spans:
                                            #     print(span.text)            
                                        elif idx == 1:
                                            spans = cell.find_all('span')
                                            print(f'phase is {spans}')
                                            if len(spans) > 0 and spans[0].text is not None and spans[0].text.strip() != "":
                                                property_name = "_".join([property_name, spans[0].text])
                                    if not empty_row:
                                        ptys_info += [property_name]                            
                                
                                dev_id, dev_name = None, ptys_info[0] # read dev_id & dev_name
                                self.download_price_list_from_table(dev_id, dev_name)                                                        
                                time.sleep(1)                                
                                self.driver.back()                                
                                


        except Exception as err:
            err_msg = err
            err_traceback = traceback.format_exc()
            self.logger.error(f'{func_name}: Error: {err_msg}')
            self.logger.error(f'{func_name}: Traceback: {err_traceback}')
        finally:
            self.close_selemium()
        
    def extract_sale_dev_from_table(self, elem, style=True, doc_type=None):
        func_name = sys._getframe().f_code.co_name
        
        soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
        tr_elems = soup.find_all('tr', style=style)
        srpe_devs = []
        srpe_devs_a_href = []
        font_classes = {'en': 'engFont', 'tc': 'hkscsFont'}
        extract_fields = ['dev_name', 'phase_no', 'phase_name', 'address', 'sub_area']
        for tr in tr_elems:
            srpe_dev = {}
            # get first cell to extract link and devId
            first_cell = tr.find('td')
            if first_cell is not None:
                elem_a = first_cell.find('a')
                srpe_devs_a_href.append(elem_a)
                # e.g. selected_dev_newly_upload.htm?devId=8748
                href = elem_a['href'] if elem_a else None
                
                # srpe_dev['href'] = href
                if href is not None:
                    match = re.search(REGEX_MATCH_DEV_ID, href)
                    srpe_dev['dev_id'] = match['dev_id'] if match is not None else None
                    
                for idx, cell in enumerate(tr.find_all('td')):                     
                    if (idx == 5) and (doc_type == DOC_TYPE_SALES_BROCHURE_LATEST):
                        try:
                            srpe_dev['revision_date'] = datetime.strptime(cell['key0'], '%Y%m%d') if not (check_empty_str(cell['key0']) or cell['key0'] == '0') else None
                            srpe_dev['exam_date'] = datetime.strptime(cell['key1'], '%Y%m%d') if not (check_empty_str(cell['key1']) or cell['key1'] == '0') else None                        
                        except Exception as err:                            
                            self.logger.error(f'{func_name}: Error: {err}')
                            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
                            
                    else:                        
                        field = extract_fields[idx]
                        for lang, font_class in font_classes.items():
                            try:
                                span = cell.find('span', class_=font_class)
                                srpe_dev[f'{field}_{lang}'] = span.text.strip() if (span) and (span.text.strip() != '') else None
                            except Exception as err:
                                srpe_dev[f'{field}_{lang}'] = None
                        
                    # find the dev_id in location link in address field
                    if 'dev_id' not in srpe_dev:                            
                        cell_a = cell.find('a')
                        cell_href = cell_a['href'] if cell_a else None
                        if cell_href is not None:
                            match = re.search(REGEX_MATCH_DEV_ID, cell_href)
                            srpe_dev['dev_id'] = match['dev_id'] if match is not None else None
                
                srpe_devs.append(srpe_dev)
        
        return srpe_devs, srpe_devs_a_href     
    
    def extract_sale_dev_from_table_old(self, elem):
        soup = BeautifulSoup(elem.get_attribute('innerHTML'), 'html.parser')
        tr_elems = soup.find_all('tr', style=True)
        srpe_devs = []
        srpe_devs_a_href = []
        font_classes = {'en': 'engFont', 'tc': 'hkscsFont'}
        extract_fields = ['dev_name', 'phase_no', 'phase_name', 'address', 'sub_area']
        for tr in tr_elems:
            srpe_dev = {}
            # get first cell to extract link and devId
            first_cell = tr.find('td')
            if first_cell is not None:
                elem_a = first_cell.find('a')
                srpe_devs_a_href.append(elem_a)
                # e.g. selected_dev_newly_upload.htm?devId=8748
                href = elem_a['href'] if elem_a else None
                
                # srpe_dev['href'] = href
                match = re.search(REGEX_MATCH_DEV_ID, href)
                srpe_dev['dev_id'] = match['dev_id'] if match is not None else None
                for idx, cell in enumerate(tr.find_all('td')): 
                    field = extract_fields[idx]
                    for lang, font_class in font_classes.items():
                        try:
                            span = cell.find('span', class_=font_class)
                            srpe_dev[f'{field}_{lang}'] = span.text if (span) and (span.text.strip() != '') else None
                        except Exception as err:
                            srpe_dev[f'{field}_{lang}'] = None
                
                srpe_devs.append(srpe_dev)
        
        return srpe_devs, srpe_devs_a_href                    
        
    def click_accept_for_popup(self):
        func_name = sys._getframe().f_code.co_name
        try:
            WebDriverWait(self.driver, self.web_data_config['selenium']['web_browser']['wait_dialog']).until(EC.alert_is_present())
            alert = self.driver.switch_to.alert
            alert.accept()
            self.logger.info(f'{func_name}: Click Alert Dialog')
        except TimeoutException as err:
            self.logger.error(f'{func_name}: Error Happen During Click Alert Dialog!')                           
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')

    def reload_searched_devs_page(self, dev_index, doc_type, srpe_dev, locate_div_id=None ):
        if dev_index > 0:
            self.driver.back()

            # if sales brochure latest (all_development.htm) not sample html div id with delta change web page
            if locate_div_id is None:
                locate_div_id = f"search_{doc_type}"
                handle_confirm_dialog = True
            else:
                handle_confirm_dialog = False
                                
                
            elem = WebDriverWait(self.driver, self.web_data_config['selenium']['web_browser']['wait_dialog']).until(
                EC.visibility_of_element_located((By.ID, locate_div_id))                    
            )
            time.sleep(self.__page_wait_time)
            self.reload_browser(handle_confirm_dialog=handle_confirm_dialog)
            
        time.sleep(self.__page_max_wait_time)                                            
        dev_url = "{}{}".format(
                self.web_data_config['website']['srpe_documents']['download_url_prefix'],
                URL_DEV.format(dev_id=srpe_dev['dev_id'])
            )
        # navigate dev url
        self.get_page(dev_url)
        
    def generate_dev_file_name_prefix(self, srpe_dev):
        dev_file_name_prefix = None
        names = ['phase_name_en', 'phase_name_tc', 'phase_no_en'] if srpe_dev['phase_name_en'] is not None else ['dev_name_en', 'dev_name_tc', 'phase_no_en']
        for name in names:
            if srpe_dev[name] is not None:
                dev_file_name_prefix = "_".join([dev_file_name_prefix, srpe_dev[name]]) if dev_file_name_prefix is not None else srpe_dev[name]
        return dev_file_name_prefix        
        
    def retrieve_pdf_meta_data(self, downloaded_file, rec):
        
        download_size_bytes = os.path.getsize(downloaded_file)
        rec['file_size_actual'] = download_size_bytes
        rec['file_name'] = os.path.basename(downloaded_file)
        # check meta data info
        pdf_reader = PdfReader(downloaded_file)
        metadata = pdf_reader.metadata
        if metadata is not None:
            try:
                rec['file_create_at'] = metadata.creation_date
                rec['file_update_at'] = metadata.modification_date
                rec['file_creator'] = metadata.creator
                rec['file_producer'] = metadata.producer
                rec['file_title'] = metadata.title
                rec['file_subject'] = metadata.subject
                rec['file_author'] = metadata.author
                rec['file_meta_data'] = json.dumps(metadata)
            except Exception as err:
                self.logger.error(f'Access meta data of pdf got problem. Error is {err}')                
        return rec        
                
    def check_downloaded_pdf_and_relocate(self, parent_window, dev_id, doc_type, downloaded_file, pdf_prop_file_name):
        func_name = sys._getframe().f_code.co_name

        download_success, downloaded_file_prop = False, None        
        # define directory for storage and create if not exists
        download_dir = os.path.join(self.document_path, f'{dev_id}', doc_type)
        if not os.path.exists(download_dir):
            os.makedirs(download_dir)
            
        downloaded_file_prop = os.path.join(download_dir, pdf_prop_file_name)
        

        self._pause_action(DELAY_TIME_TYPE_SHORT)
        
        no_of_trials = 40
        for trial in range(0, no_of_trials):
            if os.path.exists(downloaded_file):
                # firefox will create file initial by 0 before moving to temp file to actual file
                file_size = os.path.getsize(downloaded_file) 
                if file_size > 10000:
                    self.logger.info(f'{func_name}: downloaded file {downloaded_file} is complete.')
                    break
                else:
                    self.logger.error(f'{func_name}: downloaded file {downloaded_file} is not complete. File Size = {file_size}. Retry in step {trial}')
                    time.sleep(self.__step_wait_time*1)                                 
            elif trial == (no_of_trials-1):
                self.logger.error(f'{func_name}: Exit downloaded file {downloaded_file} after step {trial}')
            else:
                self.logger.error(f'{func_name}: downloaded file {downloaded_file} is not complete. Retry in step {trial}')
                time.sleep(self.__step_wait_time*1)             

        if len(self.driver.window_handles) > 1:
            child_window = self.driver.window_handles[1]
            if parent_window != child_window:
                self.driver.switch_to.window(child_window)
                self.driver.close()
                self.driver.switch_to.window(parent_window)      
                time.sleep(self.__step_wait_time)
                
                try:        
                    file_same = False     
                    download_size_bytes = os.path.getsize(downloaded_file)
                    if os.path.exists(downloaded_file_prop):
                        existing_size_bytes = os.path.getsize(downloaded_file_prop)
                        if existing_size_bytes != download_size_bytes:
                            backup_file(downloaded_file_prop)
                        else:
                            file_same = True
                    if not file_same:
                        shutil.move(downloaded_file, downloaded_file_prop)
                        # add buffer time for copy to prevent from reading pdf failure
                        time.sleep(self.__step_wait_time)
                        
                    else:
                        os.remove(downloaded_file)

                    download_success = True
                except Exception as err:
                    self.logger.error(f'{func_name}: Error: {err}')
                    self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')                                        
                
                if not os.path.exists(downloaded_file_prop): 
                    self.logger.error(f'{func_name}: error to move file from {downloaded_file} to {downloaded_file_prop}')
                else:                                                                                    
                    self.logger.info(f'{func_name}: succeed to move file from {downloaded_file} to {downloaded_file_prop}')                                      
        return download_success, downloaded_file_prop                                

    def rephrase_sales_brochure_content(self, table_dict):
        for item in table_dict:
            if 'column_1_href' in item:
                item['column_1_href'] = os.path.basename(item['column_1_href'])
        return table_dict                
    
    def download_sales_brochure(self, srpe_batch_id, srpe_devs, param, reload_page=True):
        func_name = sys._getframe().f_code.co_name
        # parent_window = self.driver.window_handles[0]
        
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        # change_datechange_date = today - timedelta(days=param['day_chooser'])
        
        # initialize here if no sales brochure is detected from given dev_id
        update_items = []
        for dev_index, srpe_dev in enumerate(srpe_devs):
            # display2 is div id in https://www.srpe.gov.hk/opip/all_development.htm
            if reload_page:
                self.reload_searched_devs_page(dev_index, param['doc_type'], srpe_dev, 'display2')
            else:
                self.logger.info(f'{func_name}: not reload page')                
            dev_file_name_prefix = self.generate_dev_file_name_prefix(srpe_dev)                                        
            self.logger.info(f'Start to process dev_index {dev_index}, {dev_file_name_prefix} ')
            sb_recs = self.extract_data_from_table('brochure', fields=['column_1', 'column_2'], formats=None, table_with_style=False )
            if len(sb_recs) > 0:
                content_dict = self.rephrase_sales_brochure_content(sb_recs)
                content = json.dumps(content_dict)            
                dev_id = srpe_dev['dev_id']
                if not self.datawh_connector.get_sales_brochure_page_downloaded(dev_id, content):
                    srpe_dev, update_item = self.convert_from_sales_brochure_to_sales_doc(srpe_batch_id, srpe_dev, sb_recs)
                    update_items.extend(update_item)
                else:
                    self.logger.info(f'Development ({dev_id}) "{dev_file_name_prefix}" of content {content} is downloaded before and skipped!')                
            else:
                self.logger.warning(f'No sales brochure is detected for {srpe_devs}')
        return {'srpe_devs': srpe_devs, 'updated_sales_brochures': update_items}
                                
    def convert_from_sales_brochure_to_sales_doc(self, srpe_batch_id, srpe_dev, sb_recs):
        func_name = sys._getframe().f_code.co_name
        
        parent_window = self.driver.window_handles[0]
        dev_id = srpe_dev['dev_id']
        sb_rec = {}
        attachments = []
        dev_file_name_prefix = self.generate_dev_file_name_prefix(srpe_dev)                                        

        content_dict = self.rephrase_sales_brochure_content(sb_recs)
        sb_rec['file_meta_data'] = json.dumps(content_dict)

        for rec_index, rec in enumerate(sb_recs):
            attachment = {}
            if rec['column_1'].upper() == 'Date of First Printing'.upper():
                try:
                    sb_rec['revision_date'] = datetime.strptime(rec['column_2'], '%d %b %Y')       
                except Exception as err:
                    self.logger.error(f'{func_name}:{err}')
            elif rec['column_1'].upper() == 'Date of Examination'.upper():
                try:
                    sb_rec['exam_date'] = datetime.strptime(rec['column_2'], '%d %b %Y')       
                except Exception as err:
                    self.logger.error(f'{func_name}:{err}')
            elif re.search(r'(sales brochure|examination record)', rec['column_1'], flags=re.IGNORECASE) is not None:
                if re.search(r'sales brochure', rec['column_1'], flags=re.IGNORECASE) is not None:
                    attachment['doc_type'] = DOC_TYPE_SALES_BROCHURE
                elif re.search(r'examination record', rec['column_1'], flags=re.IGNORECASE) is not None:
                    attachment['doc_type'] = DOC_TYPE_SALES_BROCHURE_EXAM_RECORD
                else:
                    attachment['doc_type'] = DOC_TYPE_OTHERS
                attachment['doc_name'] = rec['column_1']                  
                                        
                match = re.search(r'\(File size: (?P<file_size>.*)\)', rec['column_2'])
                if (match is not None):
                    attachment['file_size'] = match['file_size']
    
                if 'column_1_href' in rec:
                    match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, rec['column_1_href'])
                    pdf_file_name = match.group('file_name') if match is not None else None
                
                    if 'file_id' not in srpe_dev and pdf_file_name is not None:
                        srpe_dev['file_id'] = pdf_file_name[:5]

                    downloaded_file = os.path.join(self.download_path, pdf_file_name)
                    pdf_prop_file_name = self.clean_file_name(f'{dev_file_name_prefix}-{pdf_file_name}')
                    time.sleep(self.__step_wait_time)            
                    
                    # get info of reg of tran downloaded before
                    # sb_list_downloaded = self.datawh_connector.get_sales_brochure_downloaded(dev_id)
                    # record = f"{attachment['file_size']}_{pdf_file_name}".upper()
                    # if record in sb_list_downloaded:
                    #     self.logger.info(f"Record {record} of {dev_file_name_prefix} of dev id({srpe_dev['dev_id']}) has already downloaded before and skipped!")
                    #     # assign file_name to reg_of_trans as it will not go thru self.check_downloaded_pdf_and_relocate
                    #     attachment['file_name'] = f"{dev_file_name_prefix}-{os.path.basename(downloaded_file)}"
                    # else:                            
                    xpath = f"//div[@id='brochure']//table[contains(@class, 'searchResultTable')]//tr[{rec_index+1}]//a"
                    for no_of_try in range(3):
                        elem_found, elem = self.check_elems_and_click('xpath', xpath)
                        if elem_found:
                            download_success, downloaded_file_prop = self.check_downloaded_pdf_and_relocate(parent_window, dev_id, DOC_TYPE_SALES_BROCHURE, downloaded_file, pdf_prop_file_name)
                            if download_success:
                                attachment = self.retrieve_pdf_meta_data(downloaded_file_prop, attachment)                            
                                # exit for loop if successful
                                break
                        else:
                            self.logger.error(f'{func_name}: xpath {xpath} is not found. Please check. Retry {no_of_try+1}')

                    if not elem_found:
                        self.logger.error(f'{func_name}: cannot download file from {xpath}. Please check')                        
                        
                    attachments.append(attachment)
                        
        sb_rec['dev_id'] = dev_id
        sb_rec['doc_type'] = DOC_TYPE_SALES_BROCHURE
        
        # parser_config = self.datawh_connector.get_dev_parser_config(dev_id)        
        # sb_rec['remark_parser'] = parser_config['remark_parser_rt']
        # sb_rec['params_parser'] = parser_config['params_parser_rt']
     
        # updated_sbs = self.datawh_connector.create_and_update_objects([sb_rec], SrpeDevDoc, ['dev_id', 'doc_type', 'file_name'])
        updated_item = self.datawh_connector.create_sales_brochure(sb_rec, attachments)
        
        # update srpe doc related to price to SrpeBatchDevDoc table
        updated_item['srpe_batch_id'] = srpe_batch_id
            
        self.datawh_connector.create_and_update_objects([updated_item], SrpeBatchDevDoc, ['srpe_batch_id', 'srpe_dev_doc_id'])
        
        return srpe_dev, [updated_item]                            
                        
    def convert_from_reg_trans_to_sales_doc(self, srpe_batch_id, srpe_dev):
        func_name = sys._getframe().f_code.co_name
        
        dev_id = srpe_dev['dev_id']
        
        # initialize here if no reg of trans is detected from given dev_id
        reg_of_tran, updated_reg_of_trans = {}, []
        parent_window = self.driver.window_handles[0]
        
        dev_file_name_prefix = self.generate_dev_file_name_prefix(srpe_dev)                            
        reg_trans_recs = self.extract_data_from_table('transaction', fields=['column_1', 'column_2'], formats=None, table_with_style=False )

        for rec_index, rec in enumerate(reg_trans_recs):
            self.logger.info(f'Get {rec_index+1} th record in reg_trans_recs')
            if rec['column_1'].upper() == 'Date and Time of Update'.upper():
                try:
                    reg_of_tran['revision_date'] = datetime.strptime(rec['column_2'], '%d %b %Y %I:%M %p')       
                except Exception as err:
                    self.logger.error(f'{func_name}:{err}')
            elif rec['column_1'].upper() == 'Register of Transactions'.upper():
                match = re.search(r'\(File size: (?P<file_size>.*)\)', rec['column_2'])
                if (match is not None):
                    reg_of_tran['file_size'] = match['file_size']
    
                if 'column_1_href' in rec:
                    match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, rec['column_1_href'])
                    pdf_file_name = match.group('file_name') if match is not None else None
                
                    if 'file_id' not in srpe_dev and pdf_file_name is not None:
                        srpe_dev['file_id'] = pdf_file_name[:5]

                    downloaded_file = os.path.join(self.download_path, pdf_file_name)
                    pdf_prop_file_name = self.clean_file_name(f'{dev_file_name_prefix}-{pdf_file_name}')
                    time.sleep(self.__step_wait_time)
                    # doc_type_id is tranaction if transactions
                    # doc_type_id is price if price_lists
                    
                    # get info of reg of tran downloaded before
                    rt_list_downloaded = self.datawh_connector.get_reg_of_tran_downloaded(dev_id)
                    record = f"{reg_of_tran['file_size']}_{reg_of_tran['revision_date'].strftime('%Y-%m-%d_%H-%M')}_{pdf_file_name}".upper()
                    if record in rt_list_downloaded:
                        self.logger.info(f"Record {record} of {dev_file_name_prefix} of dev id({srpe_dev['dev_id']}) has already downloaded before and skipped!")
                        # assign file_name to reg_of_trans as it will not go thru self.check_downloaded_pdf_and_relocate
                        reg_of_tran['file_name'] = f"{dev_file_name_prefix}-{os.path.basename(downloaded_file)}"
                    else:                            
                        xpath = f"//div[@id='transaction']//table[contains(@class, 'searchResultTable')]//tr[2]//a"
                        for no_of_try in range(3):
                            elem_found, elem = self.check_elems_and_click('xpath', xpath)
                            if elem_found:
                                download_success, downloaded_file_prop = self.check_downloaded_pdf_and_relocate(parent_window, dev_id, DOC_TYPE_TRANSACTIONS, downloaded_file, pdf_prop_file_name)
                                if download_success:
                                    reg_of_tran = self.retrieve_pdf_meta_data(downloaded_file_prop, reg_of_tran)                            
                                    # exit for loop if successful
                                    break
                            else:
                                self.logger.error(f'{func_name}: xpath {xpath} is not found. Please check. Retry {no_of_try+1}')

                        if not elem_found:
                            self.logger.error(f'{func_name}: cannot download file from {xpath}. Please check')
                            
        # only proceed the following if reg. of trans exists 
        if len(reg_trans_recs) > 0:
                            
            # assume single record in table. as previous for loop with 2 record including header
            # *** add 1 second to force record to update in the database
            # 2 is sample case
            reg_of_tran['dev_id'] = dev_id
            reg_of_tran['doc_type'] = DOC_TYPE_TRANSACTIONS
            
            parser_config = self.datawh_connector.get_dev_parser_config(dev_id)        
            reg_of_tran['remark_parser'] = parser_config['remark_parser_rt']
            reg_of_tran['params_parser'] = parser_config['params_parser_rt']
            # for dummy update record use
            # reg_of_tran['revision_date'] = reg_of_tran['revision_date'] + timedelta(seconds=6)
            
            # for reg. of transaction, set initial record status to (I)n progress as there is only one (A)ctive status per dev_id
            # in orm model instead
        
            updated_reg_of_trans = self.datawh_connector.create_and_update_objects([reg_of_tran], SrpeDevDoc, ['dev_id', 'doc_type', 'file_name'])

            # update srpe doc related to price to SrpeBatchDevDoc table
            for item in updated_reg_of_trans:
                item['srpe_batch_id'] = srpe_batch_id
                
            self.datawh_connector.create_and_update_objects(updated_reg_of_trans, SrpeBatchDevDoc, ['srpe_batch_id', 'srpe_dev_doc_id'])
        else:
            self.logger.warning(f'No reg. of trans detected for {srpe_dev}')
        return srpe_dev, updated_reg_of_trans
    
    def download_reg_of_trans(self, srpe_batch_id, srpe_devs, param, reload_page=True):
        func_name = sys._getframe().f_code.co_name
        # parent_window = self.driver.window_handles[0]
        
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        # change_datechange_date = today - timedelta(days=param['day_chooser'])
        
        updated_reg_of_trans = []
        for dev_index, srpe_dev in enumerate(srpe_devs):
           
            if reload_page:
                self.reload_searched_devs_page(dev_index, param['doc_type'], srpe_dev)
            else:
                self.logger.info(f'{func_name}: not reload page')                
            self.logger.info(f'Start to process dev_index {dev_index}')
            
            dev_id = srpe_dev['dev_id']
            srpe_dev, updated_reg_of_tran = self.convert_from_reg_trans_to_sales_doc(srpe_batch_id, srpe_dev)
            updated_reg_of_tran.extend(updated_reg_of_tran)
        return {'srpe_devs': srpe_devs, 'updated_reg_of_trans': updated_reg_of_trans}
                
    def download_price_list_pdf_n_update_db(self, srpe_batch_id, srpe_dev, change_date, date_on_and_before, param, parent_window):
        func_name = sys._getframe().f_code.co_name

        date_on_and_before = datetime.now()+timedelta(30) if date_on_and_before is None else date_on_and_before     
        formats = {'revision_date': {'type': 'datetime', 'format': '%d %b %Y'}}
        price_lists = self.extract_data_from_table('price', fields=['price_list_no', 'file_size', 'revision_date'], formats=formats )
        price_lists = [] if price_lists is None else price_lists
        
        dev_id = srpe_dev['dev_id']
        dev_name = self.generate_dev_file_name_prefix(srpe_dev)                    
        download_price_lists = self.datawh_connector.get_price_list_downloaded(dev_id)
        processed_rows = []
        for price_idx, target_pl in enumerate(price_lists):
            record = f"{target_pl['price_list_no']}_{target_pl['file_size']}_{target_pl['revision_date'].strftime('%Y-%m-%d')}_{os.path.basename(target_pl['price_list_no_href'])}".upper()
            if target_pl['revision_date'] >= change_date and (target_pl['revision_date'] <= date_on_and_before): 
                if (record in download_price_lists):
                    self.logger.info(f'Record {record} of {dev_name} has already downloaded before and skipped!')
                else:                        
                    # download 2 price list (before & this) for comparsion
                    for process_idx in range(2):
                        row = price_idx+process_idx
                        # tr without row = 0 for previous reference
                        if (row == 0) or (row in processed_rows):
                            continue
                        # need to check file download to increase the performance
                        time.sleep(self.__step_wait_time)
                        price_list_no = price_lists[row-1]['price_list_no']
                        revision_date = price_lists[row-1]['revision_date'].strftime('%d %b %Y')                        
                        xpath = f"//div[@id='price']//table[contains(@class, 'searchResultTable')]//tr[{row}]//a"
                        self.logger.info(f"Start to download {dev_name} for price list {price_list_no} for revision date {revision_date}")
                        for no_of_try in range(3):
                            elem_found, elem = self.check_elems_and_click('xpath', xpath)
                            if elem_found:
                                self._pause_action(DELAY_TIME_TYPE_SHORT)
                                match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, price_lists[row-1]['price_list_no_href'])
                                pdf_file_name = match.group('file_name') if match is not None else None
                                
                                if 'file_id' not in srpe_dev and pdf_file_name is not None:
                                    srpe_dev['file_id'] = pdf_file_name[:5]

                                downloaded_file = os.path.join(self.download_path, pdf_file_name)

                                # define new file name for download                                        
                                pdf_prop_file_name = self.clean_file_name(f'{dev_name}-{price_list_no}-{pdf_file_name}')
                                
                                download_success, downloaded_file_prop = self.check_downloaded_pdf_and_relocate(parent_window, dev_id, param['doc_type'], downloaded_file, pdf_prop_file_name)
                                if download_success:
                                    price_lists[row-1] = self.retrieve_pdf_meta_data(downloaded_file_prop, price_lists[row-1])
                                    break
                            else:
                                self.logger.error(f'{func_name}: xpath {xpath} is not found. Please check. Retry {no_of_try+1}')

                        self.logger.info(f"Complete to download {dev_name} for price list {price_list_no} for revision date {revision_date}")                        
                        processed_rows += [row]        
                    if not elem_found:
                        self.logger.error(f'{func_name}: cannot download file from {xpath}. Please check')

            else:
                self.logger.info(f'target not within our date range: {target_pl}')
                continue
            
        parser_config = self.datawh_connector.get_dev_parser_config(dev_id)                        
        for pl in price_lists:
            pl['dev_id'] = dev_id
            pl['doc_type'] = DOC_TYPE_PRICE_LIST
            pl['remark_parser'] = parser_config['remark_parser_pl']
            pl['params_parser'] = parser_config['params_parser_pl']                
            del pl['price_list_no_href']
            
        updated_price_lists = self.datawh_connector.create_and_update_objects(price_lists, SrpeDevDoc, ['dev_id', 'doc_type', 'price_list_no'])            

        # update srpe doc related to price to SrpeBatchDevDoc table
        for pl in updated_price_lists:
            pl['srpe_batch_id'] = srpe_batch_id
        self.datawh_connector.create_and_update_objects(updated_price_lists, SrpeBatchDevDoc, ['srpe_batch_id', 'srpe_dev_doc_id'])
                                
        return updated_price_lists
        
    def download_price_list(self, srpe_batch_id, srpe_devs, srpe_devs_a_href, param, reload_page=True):
        func_name = sys._getframe().f_code.co_name
        
        parent_window = self.driver.window_handles[0]
        
        # initialize here if no price list is detected for given dev_id
        updated_price_lists = []
        
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        # day_chooser is 999. assume get all historical record
        if param['day_chooser'] != 999:
            change_date = today - timedelta(days=param['day_chooser'])
        else:            
            change_date = datetime(2000, 1, 1)
        # limit index for testing purpose
        # from_idx, to_idx = 4, 5
        # for index, srpe_dev in enumerate(srpe_devs[from_idx:to_idx]):
        for index, srpe_dev in enumerate(srpe_devs):
            if reload_page:
                self.reload_searched_devs_page(index, param['doc_type'], srpe_dev)
            else:
                self.logger.info(f'{func_name}: not reload page')
            formats = {'revision_date': {'type': 'datetime', 'format': '%d %b %Y'}}
            price_lists = self.extract_data_from_table('price', fields=['price_list_no', 'file_size', 'revision_date'], formats=formats )
            
            dev_id = srpe_dev['dev_id']
            dev_name = self.generate_dev_file_name_prefix(srpe_dev)                    
            download_price_lists = self.datawh_connector.get_price_list_downloaded(dev_id)
            processed_rows = []
            for price_idx, target_pl in enumerate(price_lists):
                record = f"{target_pl['price_list_no']}_{target_pl['file_size']}_{target_pl['revision_date'].strftime('%Y-%m-%d')}_{os.path.basename(target_pl['price_list_no_href'])}".upper()
                if target_pl['revision_date'] >= change_date: 
                    if (record in download_price_lists):
                        self.logger.info(f'Record {record} of {dev_name} has already downloaded before and skipped!')
                    else:                        
                        # download 2 price list (before & this) for comparsion
                        for process_idx in range(2):
                            row = price_idx+process_idx
                            # tr without row = 0 for previous reference
                            if (row == 0) or (row in processed_rows):
                                continue
                            # need to check file download to increase the performance
                            time.sleep(self.__step_wait_time)
                            price_list_no = price_lists[row-1]['price_list_no']
                            revision_date = price_lists[row-1]['revision_date'].strftime('%d %b %Y')                        
                            xpath = f"//div[@id='price']//table[contains(@class, 'searchResultTable')]//tr[{row}]//a"
                            self.logger.info(f"Start to download {dev_name} for price list {price_list_no} for revision date {revision_date}")
                            for no_of_try in range(3):
                                elem_found, elem = self.check_elems_and_click('xpath', xpath)
                                if elem_found:
                                    self._pause_action(DELAY_TIME_TYPE_SHORT)
                                    match = re.search(REGEX_MATCH_DOWNLOAD_FILE_NAME, price_lists[row-1]['price_list_no_href'])
                                    pdf_file_name = match.group('file_name') if match is not None else None
                                    
                                    if 'file_id' not in srpe_dev and pdf_file_name is not None:
                                        srpe_dev['file_id'] = pdf_file_name[:5]

                                    downloaded_file = os.path.join(self.download_path, pdf_file_name)

                                    # define new file name for download                                        
                                    pdf_prop_file_name = self.clean_file_name(f'{dev_name}-{price_list_no}-{pdf_file_name}')
                                    
                                    download_success, downloaded_file_prop = self.check_downloaded_pdf_and_relocate(parent_window, dev_id, param['doc_type'], downloaded_file, pdf_prop_file_name)
                                    if download_success:
                                        price_lists[row-1] = self.retrieve_pdf_meta_data(downloaded_file_prop, price_lists[row-1])
                                        break
                                else:
                                    self.logger.error(f'{func_name}: xpath {xpath} is not found. Please check. Retry {no_of_try+1}')

                            self.logger.info(f"Complete to download {dev_name} for price list {price_list_no} for revision date {revision_date}")                        
                            processed_rows += [row]        
                        if not elem_found:
                            self.logger.error(f'{func_name}: cannot download file from {xpath}. Please check')

                else:
                    continue
            
            if len(price_lists) > 0:    
                parser_config = self.datawh_connector.get_dev_parser_config(dev_id)                        
                for pl in price_lists:
                    pl['dev_id'] = dev_id
                    pl['doc_type'] = DOC_TYPE_PRICE_LIST
                    pl['remark_parser'] = parser_config['remark_parser_pl']
                    pl['params_parser'] = parser_config['params_parser_pl']                
                    del pl['price_list_no_href']
                    
                updated_price_lists = self.datawh_connector.create_and_update_objects(price_lists, SrpeDevDoc, ['dev_id', 'doc_type', 'price_list_no'])            
                
                # update srpe doc related to price to SrpeBatchDevDoc table
                for pl in updated_price_lists:
                    pl['srpe_batch_id'] = srpe_batch_id

                # update database for pl list
                self.datawh_connector.create_and_update_objects(updated_price_lists, SrpeBatchDevDoc, ['srpe_batch_id', 'srpe_dev_doc_id'])
            else:
                self.logger.warning(f'No price list detected for {srpe_devs}')                
        return {'srpe_devs': srpe_devs, 'updated_price_lists': updated_price_lists}

    def generate_folder_index_page(self, file_path):
        html_table = ""
        rows = self.datawh_connector.get_dev_phase_name_list()
        html_table += "<tr>\n"
        for row in rows:
            file_folder = os.path.join(self.document_path, str(row['dev_id']))
            html_table += f"<td>{row['pid'] if row['pid'] is not None else ''}</td>"
            html_table += f"<td>{row['pty_name'] if row['pty_name'] is not None else ''}</td>"
            html_table += f"<td><a href='file:///{file_folder}' target='_blank'>{row['dev_id']}</a></td>"
            html_table += f"<td>{row['dev_phase_name_en'] if row['dev_phase_name_en'] is not None else ''}</td>"
            html_table += f"<td>{row['dev_phase_name_tc'] if row['dev_phase_name_tc'] is not None else ''}</td>"
            html_table += f"<td>{row['phase_no_en'] if row['phase_no_en'] is not None else ''}</td>"
            html_table += f"<td>{row['sales_manager'] if row['sales_manager'] is not None else ''}</td>"
            html_table += f"<td>{row['dev_doc_revision_date'] if row['dev_doc_revision_date'] is not None else ''}</td></tr>\n"

        folder_content = """
        <!DOCTYPE html>
        <html>
        <head>
        <style>
            table {{
                border-collapse: collapse;
                width: 100%;
                margin-top: 20px;
            }}
            th, td {{
                border: 1px solid black;
                padding: 8px;
                text-align: left;
            }}
            th {{
                background-color: #f2f2f2;
            }}
            .filter-row input {{
                width: 100%;
                padding: 4px;
                margin: 2px 0;
                box-sizing: border-box;
            }}
        </style>
        </head>
        <body>
        <table id="dataTable">
            <tr>
                <th>PID</th>
                <th>Pty Name</th>
                <th>Dev Id</th>
                <th>Dev. Phase Name(en)</th>
                <th>Dev. Phase Name(tc)</th>
                <th>Phase No</th>
                <th>Sales Manager</th>
                <th>Revision Date</th>
            </tr>
            <tr class="filter-row">
                <td><input type="text" class="filter-input" data-column="0"></td>
                <td><input type="text" class="filter-input" data-column="1"></td>
                <td><input type="text" class="filter-input" data-column="2"></td>
                <td><input type="text" class="filter-input" data-column="3"></td>
                <td><input type="text" class="filter-input" data-column="4"></td>
                <td><input type="text" class="filter-input" data-column="5"></td>
                <td><input type="text" class="filter-input" data-column="6"></td>
                <td><input type="text" class="filter-input" data-column="7"></td>
            </tr>
            {html_table}
        </table>

        <script>
        document.querySelectorAll('.filter-input').forEach(input => {{
            input.addEventListener('input', function() {{
                const column = this.getAttribute('data-column');
                const filterValue = this.value.toLowerCase();
                const table = document.getElementById('dataTable');
                const rows = table.getElementsByTagName('tr');
                
                for (let i = 2; i < rows.length; i++) {{
                    const cell = rows[i].getElementsByTagName('td')[column];
                    const content = cell.textContent || cell.innerText;
                    rows[i].style.display = content.toLowerCase().includes(filterValue) ? '' : 'none';
                }}
            }});
        }});
        </script>
        </body>
        </html>
        """.format(html_table=html_table)

        folder_index_file = os.path.join(file_path, "index.html")
        with open(folder_index_file, "w", encoding='UTF-8') as file:
            file.write(folder_content)

        processed_rows = [
        {k: v.isoformat() if isinstance(v, datetime) else v for k, v in row.items()}
        for row in rows
        ]
        folder_json_file = os.path.join(file_path, "index.json")                    
        json_str = json.dumps(processed_rows, ensure_ascii=False)
        with open(folder_json_file, "w", encoding='UTF-8') as file:
            file.write(json_str)
            
            

    def send_email_for_updated_sales_brochure(self, batch_id, start_time: DateTime, email_start_time: DateTime=None, search_params='search_params_by_day', email_list='sales_brochure'):
        func_name = sys._getframe().f_code.co_name
        sql, email_content = '', None

        # send email for affect records 
        email_start_time = start_time if email_start_time is None else email_start_time
        process_time_str = email_start_time.strftime("%d/%b/%Y %H:%M:%S")
        last_update = f"to_date('{process_time_str}', 'dd/mon/yyyy hh24:mi:ss')"           
        doc_type = DOC_TYPE_SALES_BROCHURE
        sqls = []
        # for doc_type in [DOC_TYPE_TRANSACTIONS, DOC_TYPE_PRICE_LIST]:
        for param in self.web_data_config['website']['srpe_documents'][search_params]:
            if (param['enabled']):
                doc_type = param['doc_type']
                if doc_type in [DOC_TYPE_SALES_BROCHURE, DOC_TYPE_SALES_BROCHURE_LATEST]:                    
                    sql = f"""        
    select t1.srpe_batch_id, t1.dev_id, t1.doc_type, t1.dev_phase_name_en, t1.dev_phase_name_tc, 
    t1.phase_no_en, t1.phase_no_tc, 
    t1.revision_date, t1.exam_date, t2.doc_name, t2.file_name, t1.create_at, t1.pid  
    from {VIEW_SRPE_BATCH_DEV_DOC_DESC_V} t1 
    inner join {TABLE_SRPE_DEV_DOC_ATTACHMENT} t2 on t1.SRPE_DEV_DOC_ID = t2.SRPE_DEV_DOC_ID
    where t1.doc_type='{DOC_TYPE_SALES_BROCHURE}' and srpe_batch_id={batch_id}
    order by t1.srpe_dev_doc_id, t2.SRPE_DEV_DOC_ATTACHMENT_ID     
                    """
                                    
                    sqls.append(sql)
                    self.logger.info(f'sql to run: {sql}')
                    
                    break
                
        html_table = ''

        folder_index_file = os.path.join(self.document_path, "index.html")
        folder_index_path = ''.join(['file:///',folder_index_file.replace('\\', '/')])        
        
        try:
            recs = self.datawh_connector.query_to_dict(sql)
            if len(recs) > 0:
                html_table += "<table border='1'><tr><th>PID</th><th>Name of Development</th><th>Doc. Type</th><th>Doc Name</th><th>File Name</th><th>Folder</th><th>1st Print Date</th><th>Exam. Date</th><th>Create Date</th></tr>"
                for index, row in enumerate(recs):
                    name_dev_ls = []
                    for field_name in ['dev_phase_name_en','dev_phase_name_tc','phase_no_en']:
                        if row[field_name] is not None:
                            name_dev_ls.append(row[field_name])
                    file_name = row['file_name']
                    file_folder = os.path.join(self.document_path, str(row['dev_id']), DOC_TYPE_SALES_BROCHURE)
                    file_path = os.path.join(self.document_path, str(row['dev_id']), DOC_TYPE_SALES_BROCHURE, file_name)
                    file_path = file_path.replace('\\', '/')
                    file_cell = f'<a href="file:///{file_path}">{file_name}</a>' 
                    folder_cell = f"<a href='file:///{file_folder}'>Folder</a>" 
                    create_date = datetime.strftime(row['create_at'], '%d-%b-%Y %H:%M') if row['create_at'] is not None else ''
                    
                    html_table += f"<tr><td>{row['pid']}</td>"
                    html_table += f"<td>{'/'.join(name_dev_ls)}</td><td>{doc_type.title().replace('_', ' ') if row['dev_id'] is not None else ''}</td>"
                    html_table += f"<td>{row['doc_name']}</td>"
                    html_table += f"<td>{file_cell}</td>"
                    html_table += f"<td>{folder_cell}</td>"                        
                    html_table += f"<td>{row['revision_date'] if row['revision_date'] is not None else '' }</td>"
                    html_table += f"<td>{row['exam_date'] if row['exam_date'] is not None else '' }</td>"
                    html_table += f"<td>{create_date}</td>"
                html_table += "</table><br>"

            # Email content
            email_content = """
<!DOCTYPE html>
<html>
<head>
    <style>
        table {{
            border-collapse: collapse;
            width: 100%;
        }}
        th, td {{
            border: 1px solid black;
            padding: 4px;
            text-align: left;
        }}
    </style>            
</head>
<body>
    <p>Dear all,</p>
    <p>Please find updated sales documents from <a href='{folder_index_path}'>srpe.gov.hk</a> as follows.</p>
    {html_table}
    <p>Best regards,<br>System</p>
</body>
</html>
            """.format(html_table=html_table, folder_index_path=folder_index_path)            
            # for sales brochure. Only send email when new/revised sales brochure
            if len(recs) > 0:
                sender = None
                to_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['to_emails']
                cc_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['cc_emails']
                bcc_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['bcc_emails']
                subject = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['subject'].format(process_time=email_start_time.strftime('%Y/%m/%d %H:%M'))
                self.notification.send_email(sender, to_emails, cc_emails=cc_emails, bcc_emails=bcc_emails, subject= subject, email_content=email_content)
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: SQL: {sql}')            
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')        
        
        return email_content            
            

    def send_email_for_updated_sales_docs(self, batch_id, start_time: DateTime, email_start_time: DateTime=None, search_params='search_params_by_day', email_list='price_list', param_doc_type_selected=None):
        email_content = None
        func_name = sys._getframe().f_code.co_name
        # send email for affect records 
        email_start_time = start_time if email_start_time is None else email_start_time
        process_time_str = email_start_time.strftime("%d/%b/%Y %H:%M:%S")
        last_update = f"to_date('{process_time_str}', 'dd/mon/yyyy hh24:mi:ss')"           
        sqls = []
        # for doc_type in [DOC_TYPE_TRANSACTIONS, DOC_TYPE_PRICE_LIST]:
        for param in self.web_data_config['website']['srpe_documents'][search_params]:
            if (param['enabled'] and (param_doc_type_selected is None or param['doc_type'] == param_doc_type_selected)):
                doc_type = param['doc_type']
                sql_revision = ''               
                if doc_type == DOC_TYPE_PRICE_LIST: 
                    revision_start_time = start_time - timedelta(days=param['day_chooser'])
                    revision_start_time = revision_start_time.strftime("%d/%b/%Y")
                    revision_start_time = f"to_date('{revision_start_time}', 'dd/mon/yyyy')"           
                    sql_revision = f'and revision_date >= {revision_start_time}'
                    
                sql = f"""
    select dev_id, doc_type, dev_phase_name_en, dev_phase_name_tc, phase_no_en, 
    revision_date, file_name, create_at, rec_count, pid, phase_no_tc from {VIEW_SRPE_BATCH_DEV_DOC_DESC_V}
    where doc_type='{doc_type}' and srpe_batch_id={batch_id}
    and file_name is not null {sql_revision}
    order by dev_phase_name_en
                """
                                
                sqls.append(sql)
                self.logger.info(f'sql to run: {sql}')
        html_table = ''

        folder_index_file = os.path.join(self.document_path, "index.html")
        folder_index_path = ''.join(['file:///',folder_index_file.replace('\\', '/')])

        try:
            
        
            for index, sql in enumerate(sqls):
            
                cursor = self.datawh_connector.connection.cursor()
                cursor.execute(sql)
                rows = cursor.fetchall()

                # Convert rows to an HTML table
                if index > 0:
                    html_table += "<br/>"
                
                if len(rows) > 0:
                    html_table += "<table border='1'><tr><th>PID</th><th>Name of Development</th><th>Doc. Type</th><th>File Name</th><th>Folder</th><th>CSV</th><th>Revision Date</th><th>Create Date</th><th>Record Count</th></tr>"
                    # html_table += "<table border='1'><tr><th>Name of Development</th><th>Doc. Type</th><th>File Name</th><th>Folder</th><th>Revision Date</th><th>Create Date</th><th>Record Count</th></tr>"
                
                    for row in rows:
                        revision_date = datetime.strftime(row[5], '%d-%b-%Y %H:%M') if row[5] is not None else ''
                        create_date = datetime.strftime(row[7], '%d-%b-%Y %H:%M') if row[7] is not None else ''
                        doc_type = row[1]
                        file_name = row[6]
                        record_count = row[8]
                        pid = row[9]
                        file_path = os.path.join(self.document_path, str(row[0]), doc_type, file_name)
                        # convert to file url safe chars
                        file_folder = os.path.join(self.document_path, str(row[0]), doc_type)
                        csv_file_folder = os.path.join(self.document_path, str(row[0]), doc_type, 'csv')
                        file_path = file_path.replace('\\', '/')
                        # not working in outlook html email but work in html file
                        # file_path = urllib.parse.quote(file_path, safe='/:', encoding="utf-8")
                        file_cell = f'<a href="file:///{file_path}">{row[6]}</a>' 
                        folder_cell = f"<a href='file:///{file_folder}'>Folder</a>" 
                        csv_folder_cell = f"<a href='file:///{csv_file_folder}'>CSV</a>" 
                        name_dev_ls = []
                        for idx in (2,3,4):
                            if row[idx] is not None:
                                name_dev_ls.append(row[idx])
                        html_table += f"<tr><td>{pid}</td>"
                        html_table += f"<td>{'/'.join(name_dev_ls)}</td><td>{doc_type.title().replace('_', ' ') if row[1] is not None else ''}</td>"
                        html_table += f"<td>{file_cell}</td>"
                        html_table += f"<td>{folder_cell}</td>"
                        if doc_type == DOC_TYPE_PRICE_LIST:
                            html_table += f"<td>{csv_folder_cell}</td>"
                        else:
                            html_table += f"<td></td>"
                            
                        html_table += f"<td>{revision_date}</td>"
                        html_table += f"<td>{create_date}</td>"
                        html_table += f"<td>{record_count}</td></tr>"
                    html_table += "</table><br>"

            # Email content
            email_content = """
<!DOCTYPE html>
<html>
<head>
    <style>
        table {{
            border-collapse: collapse;
            width: 100%;
        }}
        th, td {{
            border: 1px solid black;
            padding: 4px;
            text-align: left;
        }}
    </style>            
</head>
<body>
    <p>Dear all,</p>
    <p>Please find updated sales documents from <a href='{folder_index_path}'>srpe.gov.hk</a> as follows.</p>
    {html_table}
    <p>Best regards,<br>System</p>
</body>
</html>
            """.format(html_table=html_table, folder_index_path=folder_index_path)            
            sender = None
            to_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['to_emails']
            cc_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['cc_emails']
            bcc_emails = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['bcc_emails']
            subject = self.web_data_config['website']['srpe_documents']['email_notification'][email_list]['subject'].format(process_time=email_start_time.strftime('%Y/%m/%d %H:%M'))
            self.notification.send_email(sender, to_emails, cc_emails=cc_emails, bcc_emails=bcc_emails, subject= subject, email_content=email_content)
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: SQL: {sql}')            
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')        
        
        return email_content

    def download_sales_doc_by_dev_name(self, srpe_batch_id):
        func_name = sys._getframe().f_code.co_name
        
        process_complete, process_start_time = True, datetime.now()
        self.logger.info(f'{func_name}: Download Srpe documents starts')
        
        elem_found = False
        
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                    
        self.open_selenium()        
        # go to start up page
        try:
            url = self.web_data_config['website']['srpe_documents']['url']
            self.get_page(url)
            
            parent_window = self.driver.window_handles[0]
                # "//a[@title='Index for Residential Developments']//img",
            
            # navigate to the dev name search
            xpaths = (
                "//a[@title='Search for Residential Developments']//img",
                "//input[@name='agree']",
                "//input[@id='continueBtn']",                
                "//input[@id='name_of_development']",
                "//input[@id='submitBtn']"
                    )
            
            for xpath in xpaths:
                elem_found, elem = self.check_elems_and_click(By.XPATH, xpath)
                self._pause_action(DELAY_TIME_TYPE_SHORT)
                
            for item in self.web_data_config['website']['srpe_documents']['search_params_by_dev_name']:
                if item['day_chooser'] != 999:
                    change_date = today - timedelta(days=item['day_chooser'])
                else:            
                    change_date = datetime(2000, 1, 1)        
                
                for index, dev_name in enumerate(item['dev_names']):
                    if index > 0:
                        self.driver.back()
                        try:
                            for no_of_try in range(0, 4):
                                elem_found, elem = self.check_elems(By.XPATH, "//div[@class='content_sub_title']")
                                if elem_found:
                                    break
                                
                                time.sleep(self.__page_wait_time)                                
                        except Exception as err:
                            self.logger.error(f'{func_name}: Error: {err}')        
                            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
                    # ?? need to remove reload browser              
                    # self.reload_browser()          
                    self.driver.execute_script("location.reload(true);")
                    time.sleep(2)                                                              
                    srpe_dev = None
                    elem_found, elem = False, None
                    # clear search field first
                    elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='resetBtn']")    
                    time.sleep(2)
                    elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='resetBtn']")    
                    time.sleep(2)
                    elem_found, elem = self.check_elems_and_sendkeys(By.XPATH, "//input[@id='dnbn_combo']", dev_name)
                    self.logger.info(f'Send Key for development [{dev_name}]')
                    time.sleep(1)
                    
                    try:
                    
                        # FOR koko hill move down twice for select koko hill 1
                        if dev_name.upper() in ('KOKO HILLS','MONACO ONE'):
                            elem.send_keys(Keys.ARROW_DOWN)
                        elem.send_keys(Keys.ARROW_DOWN)
                            
                        # elem.send_keys(Keys.ARROW_UP)
                        time.sleep(1)
                        elem.send_keys(Keys.ENTER)
                        time.sleep(self.__step_wait_time)
                        # set focus to another textbox in order to make autocomplete of search dev name text disappear
                        elem_found_dummy, elem_dummy = self.check_elems_and_sendkeys(By.XPATH, "//input[@id='SearchBar_Input0']", ' ')
                        self._pause_action(DELAY_TIME_TYPE_SHORT)

                    except Exception as err:
                        self.logger.error(f'{func_name}: Error: {err}')
                        self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
                        continue
                                            
                    if elem_found:
                        elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='submitBtn']")    
                        # need check whether the page is go to https://www.srpe.gov.hk/opip/dev_bldg_search_result.htm successfully
                        self._pause_action(DELAY_TIME_TYPE_SHORT)
                        
                        if elem_found:
                            # check whether more than one properties searched such as "IN ONE" self.logger.info(f"More than ONE records found by property name search!"")
                            elem_found, elem = self.check_elems(By.XPATH, "//div[normalize-space()='Search Results']") 
                            # implement more than one result
                            if elem_found:
                                elem_found, elem = self.check_elem(By.XPATH,  f"//div[@id='display2']//table[@id='sort_table']")
                                if elem_found:
                                    srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem, style=True)
                                    # update SrpeDev as it may discover in the first time before saving his document(e.g rt, pl)
                                    self.datawh_connector.create_and_update_objects(srpe_devs, SrpeDev, ['dev_id'])
                                                                                                                        
                                    for sub_dev_index, srpe_dev in enumerate(srpe_devs):
                                        if sub_dev_index > 0:
                                            self.driver.back()
                                            self.reload_browser()  
                                        
                                        dev_url = "{}selected_dev.htm?devId={}".format(
                                                self.web_data_config['website']['srpe_documents']['download_url_prefix'],
                                                srpe_dev['dev_id']
                                            )
                                        self.get_page(dev_url)
                                        self._pause_action(DELAY_TIME_TYPE_SHORT)
                                        self.convert_from_reg_trans_to_sales_doc(srpe_batch_id,  srpe_dev)
                                    # one more back from multiple result to search screen
                                    self.driver.back()    
                            # only one result matched and show detail page by dev name
                            else:
                                # get dev name, address and etc under same page  https://www.srpe.gov.hk/opip/dev_bldg_search_result.htm
                                doc_type, search_table_id = item['doc_type'], item['search_table_id']
                                
                                date_on_and_before = datetime.strptime(item['date_on_and_before'], '%Y-%m-%d') if 'date_on_and_before' in item else None
                                elem_found, elem = self.check_elem(By.XPATH,  f"//div[@id='display2']//table[@id='sort_table']")
                                if elem_found:
                                    srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem, style=False)
                                    srpe_dev = srpe_devs[0]
                                    # update SrpeDev as it may discover in the first time before saving his document(e.g rt, pl)
                                    self.datawh_connector.create_and_update_objects(srpe_devs, SrpeDev, ['dev_id'])
                                
                                if item['doc_type'] == DOC_TYPE_PRICE_LIST and item['enabled']:
                                    updated_price_lists = self.download_price_list_pdf_n_update_db(srpe_batch_id, srpe_dev, change_date, date_on_and_before, item, parent_window)
                                elif item['doc_type'] == DOC_TYPE_TRANSACTIONS and item['enabled']:

                                    # under individual dev property page, extract transaction data from 
                                    # reg_trans_recs sample
                                    # [{'column_1': 'Date and Time of Update', 'column_2': '12 Jan 2024 06:00 PM'}, {'column_1': 'Register of Transactions', 'column_1_href': 'download/search_residential_development/trx/e3457f44-3306-4be0-b215-fd40d7a18ee3/73904/68318240112001RT.pdf', 'column_2': '(File size: 303KB)'}]"
                                    # extract_data_from_table(self, html_price_id, fields, formats=None, table_with_style=True)

                                    self.convert_from_reg_trans_to_sales_doc(srpe_batch_id, srpe_dev)

        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            process_complete = False
        finally:
            self.close_selemium()
            self.logger.info(f'{func_name}: Download of Srpe documents completes')

        return {'process_complete': process_complete, 'process_start_time': process_start_time }
        
    def download_sales_brochure_latest_date(self, srpe_batch_id):
        func_name = sys._getframe().f_code.co_name
        
        process_complete, process_start_time = True, datetime.now()
        self.logger.info(f'{func_name}: Download Srpe documents starts')
        
        elem_found = False
        day_chooser, srpe_devs_to_process = 0, []
        self.open_selenium()    
        
        try:
            url = self.web_data_config['website']['srpe_documents']['all_dev_url']
            self.get_page(url)
            xpaths = (
                "//div[@class='dropdown_m1']//a[@title='Newly Uploaded Sales Documents'][normalize-space()='Newly Uploaded Sales Documents']",
                "//input[@name='agree']",
                "//input[@id='continueBtn']"
                    )
            for xpath in xpaths:
                elem_found, elem = self.check_elems_and_click(By.XPATH, xpath)
                # link_elem = self.driver.find_element(by='xpath', value=xpath)
                # link_elem.click()
                self._pause_action(DELAY_TIME_TYPE_SHORT)
                
            self.get_page(url)
            self._pause_action(DELAY_TIME_TYPE_SHORT)                
            elem_found, elem = self.check_elem(By.XPATH,  f"//table[@id='sort_table']")
            if elem_found:
                param = None
                for param in self.web_data_config['website']['srpe_documents']['search_params_by_day']:
                    if param['doc_type'] == DOC_TYPE_SALES_BROCHURE_LATEST:
                        day_chooser = param['day_chooser']
                        compare_date = datetime.combine(date.today(), datetime.min.time()) - timedelta(days=day_chooser)
                        break
                
                srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem, doc_type=DOC_TYPE_SALES_BROCHURE_LATEST)
                srpe_devs_clean = copy.deepcopy(srpe_devs)
                for item in srpe_devs_clean:
                    if (item['revision_date'] is not None and item['revision_date'] >= compare_date) or \
                        (item['exam_date'] is not None and item['exam_date'] >= compare_date):
                        item_copy = copy.deepcopy(item)                            
                        srpe_devs_to_process.append(item_copy)
                    
                    del item['revision_date']
                    del item['exam_date']
                # update dev property master data to database                    
                
                self.logger.info(f'Total {len(srpe_devs_to_process)} record for {day_chooser} days changed are found ')

                self.datawh_connector.create_and_update_objects(srpe_devs_clean, SrpeDev, ['dev_id'])
                result = self.download_sales_brochure(srpe_batch_id, srpe_devs_to_process, param)
                
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            process_complete = False
        finally:
            self.close_selemium()
            self.logger.info(f'{func_name}: Download of Srpe documents completes')

        return {'process_complete': process_complete, 'process_start_time': process_start_time }

        
        
    def download_sales_doc(self, srpe_batch_id):
        func_name = sys._getframe().f_code.co_name
        
        process_complete, process_start_time = True, datetime.now()
        self.logger.info(f'{func_name}: Download Srpe documents starts')
        
        elem_found = False
        self.open_selenium()        
        # go to start up page
        try:
            url = self.web_data_config['website']['srpe_documents']['url']
            self.get_page(url)
            
            parent_window = self.driver.window_handles[0]
                # "//a[@title='Index for Residential Developments']//img",
            
            xpaths = (
                "//div[@class='dropdown_m1']//a[@title='Newly Uploaded Sales Documents'][normalize-space()='Newly Uploaded Sales Documents']",
                "//input[@name='agree']",
                "//input[@id='continueBtn']"
                    )

                # "//div[@class='dropdown_m1']//a[@title='Newly Uploaded Sales Documents'][normalize-space()='Newly Uploaded Sales Documents']"
                            
            for xpath in xpaths:
                elem_found, elem = self.check_elems_and_click(By.XPATH, xpath)
                # link_elem = self.driver.find_element(by='xpath', value=xpath)
                # link_elem.click()
                self._pause_action(DELAY_TIME_TYPE_SHORT)
            # fill in day chooser for different type    
            for param in self.web_data_config['website']['srpe_documents']['search_params_by_day']:
                doc_type, day_chooser = param['doc_type'], param['day_chooser']
                self.driver.execute_script(
                    f'$("#{doc_type}_day_chooser").val("{day_chooser}").change();'
                )
                time.sleep(self.__step_wait_time)                                              

            elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='submitBtn']")
            for param in self.web_data_config['website']['srpe_documents']['search_params_by_day']:
                # search_table_id contain table suffix id of sortTable from html dom
                doc_type, search_table_id = param['doc_type'], param['search_table_id']
                xpath = f"//div[@id='search_{doc_type}']//div[@id='totCnt{search_table_id}']"
                elem_found, elem = self.check_elem(By.XPATH, xpath)
                
                # get no of record searched                
                no_of_rec = int(elem.get_attribute("innerHTML")) if elem_found else 0               
                if no_of_rec > 0: 
                    elem_found, elem = self.check_elem(By.XPATH,  f"//table[@id='sortTable{search_table_id}']")
                    if elem_found:
                        srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem)
                        self.datawh_connector.create_and_update_objects(srpe_devs, SrpeDev, ['dev_id'])
                    if (param['doc_type'] == DOC_TYPE_PRICE_LIST) and param['enabled']:
                        result = self.download_price_list(srpe_batch_id, srpe_devs, srpe_devs_a_href, param)
                        self.datawh_connector.create_and_update_objects(result['srpe_devs'], SrpeDev, ['dev_id'])
                    elif (param['doc_type'] == DOC_TYPE_SALES_ARRANGEMENT) and param['enabled']:
                        pass                  
                    elif (param['doc_type'] == DOC_TYPE_TRANSACTIONS) and param['enabled']:
                        result = self.download_reg_of_trans(srpe_batch_id, srpe_devs, param)
                        pass                
                    elif (param['doc_type'] == DOC_TYPE_SALES_BROCHURE) and param['enabled']:
                        result = self.download_sales_brochure(srpe_batch_id, srpe_devs, param)
                                    
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            process_complete = False
        finally:
            self.close_selemium()
            self.logger.info(f'{func_name}: Download of Srpe documents completes')

        return {'process_complete': process_complete, 'process_start_time': process_start_time }

    def download_sales_doc_by_dev_id(self, srpe_batch_id, dev_id ):
        func_name = sys._getframe().f_code.co_name
        
        process_complete, process_start_time = True, datetime.now()
        self.logger.info(f'{func_name}: Download Srpe documents starts')
        
        elem_found = False
        self.open_selenium()        
        # go to start up page
        try:
            url = self.web_data_config['website']['srpe_documents']['url']
            self.get_page(url)
            
            parent_window = self.driver.window_handles[0]
            
            xpaths = (
                "//div[@class='dropdown_m1']//a[@title='Newly Uploaded Sales Documents'][normalize-space()='Newly Uploaded Sales Documents']",
                "//input[@name='agree']",
                "//input[@id='continueBtn']"
                    )
                            
            for xpath in xpaths:
                elem_found, elem = self.check_elems_and_click(By.XPATH, xpath)
                self._pause_action(DELAY_TIME_TYPE_SHORT)

            # click submit for day change download page
            elem_found, elem = self.check_elems_and_click(By.XPATH, "//input[@id='submitBtn']")

            self._pause_action(DELAY_TIME_TYPE_SHORT)
            dev_url = "{}{}".format(
                    self.web_data_config['website']['srpe_documents']['download_url_prefix'],
                    URL_DEV.format(dev_id=dev_id)
                )                        
            self.get_page(dev_url)

            # check element in website exist
            doc_type = DOC_TYPE_PRICE_LIST
            self._pause_action(DELAY_TIME_TYPE_SHORT)            
            
            # get dev. prop. info table
            elem_found, elem = self.check_elem(By.XPATH, "//div[@id='display2']//table[@id='sort_table']")           
            if elem_found:
                srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem, style=False)
                # update SrpeDev as it may discover in the first time before saving his document(e.g rt, pl)
                self.datawh_connector.create_and_update_objects(srpe_devs, SrpeDev, ['dev_id'])
            else:
                self.logger.error(f'{func_name}: Development info. is not found')
                
            for param in self.web_data_config['website']['srpe_documents']['search_params_by_day']:
                # search_table_id contain table suffix id of sortTable from html dom
                # doc_type, search_table_id = param['doc_type'], param['search_table_id']
                # xpath = f"//div[@id='search_{doc_type}']//div[@id='totCnt{search_table_id}']"
                # elem_found, elem = self.check_elem(By.XPATH, xpath)
                
                # # get no of record searched                
                # no_of_rec = int(elem.get_attribute("innerHTML")) if elem_found else 0               
                # if no_of_rec > 0: 
                #     elem_found, elem = self.check_elem(By.XPATH,  f"//table[@id='sortTable{search_table_id}']")
                #     if elem_found:
                #         srpe_devs, srpe_devs_a_href = self.extract_sale_dev_from_table(elem)
                #         self.datawh_connector.create_and_update_objects(srpe_devs, SrpeDev, ['dev_id'])
                if (param['doc_type'] == DOC_TYPE_PRICE_LIST) and param['enabled']:
                    result_pl = self.download_price_list(srpe_batch_id, srpe_devs, srpe_devs_a_href, param, reload_page=False)
                elif (param['doc_type'] == DOC_TYPE_TRANSACTIONS) and param['enabled']:
                    result_rt = self.download_reg_of_trans(srpe_batch_id, srpe_devs, param, reload_page=False)
                elif (param['doc_type'] == DOC_TYPE_SALES_BROCHURE) and param['enabled']:
                    result_sb = self.download_sales_brochure(srpe_batch_id, srpe_devs, param, reload_page=False)
                elif (param['doc_type'] == DOC_TYPE_SALES_ARRANGEMENT) and param['enabled']:
                    pass                  

                    # self.datawh_connector.create_and_update_objects(result['srpe_devs'], SrpeDev, ['dev_id'])
                                    
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            process_complete = False
        finally:
            self.close_selemium()
            self.logger.info(f'{func_name}: Download of Srpe documents completes')

        return {'process_complete': process_complete, 'process_start_time': process_start_time }
