import logging
import pandas as pd
import numpy as np
import time
import re
import os
import sys
import traceback
from typing import Dict
from logging import Logger
from utils import Notification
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
from datetime import datetime
from providers import DatawhConnector
from utils import is_subset

class PropertyAgencyWebDataConnector:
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
        
        self.__step_wait_time = self.web_data_config['selenium']['web_browser']['step_wait_time'] 
        self.__page_wait_time = self.web_data_config['selenium']['web_browser']['page_wait_time']        
        self.__page_max_wait_time = self.web_data_config['selenium']['web_browser']['page_max_wait_time']

    def check_browser_available(self):
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            for path in self.web_data_config['selenium']['web_browser']['firefox']['paths']:
                self.browser_path = path.format(user_login=os.getlogin())
                if os.path.exists(self.browser_path):
                    return True
        
        return False            
        
    def open_selenium(self):
        func_name = sys._getframe().f_code.co_name
     
        if self.web_data_config['selenium']['driver'].lower() == 'firefox':
            self.browser_options.binary_location = self.browser_path
            try:
                self.driver = webdriver.Firefox()            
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
    
    def extract_data_centaline(self):
        self.open_selenium()
        url = self.web_data_config['website']['centaline_property']['url']
        self.get_page(url)
        prop_infos = self.driver.find_elements(By.CLASS_NAME, 'result-main')
        page_count = 0
        output_with_header = []
        final_output = []
        final_date_list = []
        updated_final_output = []
        total_page_to_extract = self.web_data_config['website']['centaline_property']['total_page_to_extract']
        while page_count < total_page_to_extract:
            prop_info_header = self.driver.find_elements(By.CLASS_NAME, 'cv-structured-list-heading')
            header_values = [header.text.strip() for header in prop_info_header]
            header_values = ['Info_Date' if header == 'Date' else header for header in header_values]
            header_values = [header.replace(' ','_') for header in header_values]
            header_values = [header.replace('_(%)','').upper() for header in header_values]

            for prop_info in prop_infos:
                prop_info_detail = prop_info.find_elements(By.CLASS_NAME, 'bx--structured-list-tbody')
                for info_detail in prop_info_detail:
                    entries = re.split(r'(?=\d{4}-\d{2}-\d{2})', info_detail.text.strip())
                    output_list = []

                    for entry in entries:
                        lines = [line.strip() for line in entry.strip().split('\n') if line.strip()]
                        if lines:
                            if not len(lines[2]) == 1:
                                lines.insert(2,None)
                            output_list.append(lines)

            output_with_header = [dict(zip(header_values, sublist)) for sublist in output_list]
            for entry in output_with_header:
                if 'INFO_DATE' in entry:
                    entry['INFO_DATE'] = datetime.strptime(entry['INFO_DATE'], '%Y-%m-%d')
            final_output.extend(output_with_header)
            distinct_date_values = {d['INFO_DATE'] for d in final_output for key in d}
            date_list = list(distinct_date_values)
            final_date_list.extend(date_list)
            
            try:
                next_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CLASS_NAME, 'btn-next'))
                )
                
                next_button.click()
                time.sleep(self.__page_wait_time)
                page_count += 1

            except Exception as e:
                self.logger.info(f'Error: {e}')
                self.close_selemium()
        
        final_date_list = list(set(final_date_list))
        historical_prop_info = self.datawh_connector.get_historial_scraped_prop_info_cl(final_date_list)
        for value in final_output:
            value = {k.lower(): v for k, v in value.items()}
            if value not in historical_prop_info:
                updated_final_output.append(value)
        
        self.logger.info(f"{len(updated_final_output)} new records found")

        return updated_final_output
    
    def extract_data_ricacorp(self):
        self.open_selenium()
        url = self.web_data_config['website']['ricacorp_property']['url']
        self.get_page(url)

        dropdown_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(@class, 'mat-menu-trigger') and .//span[text()='Buy/Rent']]"))
                )
        dropdown_button.click()
        
        time.sleep(self.__page_wait_time)
        
        dropdown_menu = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.mat-menu-panel")))
        
        rent_option = dropdown_menu.find_element(By.XPATH, ".//button[contains(., 'Rent')]")

        self.driver.execute_script("arguments[0].click();", rent_option)
        
        time.sleep(self.__page_wait_time)
        
        page_count = 0
        headers = self.driver.find_element(By.TAG_NAME, 'mat-header-row').text.split('\n')
        headers.remove('Floor Plan')
        header_values = [header.replace(' ','_').lower() for header in headers]
        output_with_header = []
        final_output = []
        final_date_list = []
        updated_final_output = []
        total_page_to_extract = self.web_data_config['website']['ricacorp_property']['total_page_to_extract']
        while page_count < total_page_to_extract:
            prop_infos = self.driver.find_elements(By.CSS_SELECTOR, 'mat-row')
            output_list = []
            for row in prop_infos:
                cells = row.find_elements(By.TAG_NAME, 'mat-cell')
                row_data = [cell.text.replace('\n',' ') for cell in cells if cell.text != '']
                output_list.append(row_data)
            output_with_header = [dict(zip(header_values, sublist)) for sublist in output_list]
            for entry in output_with_header:
                if 'registration_date' in entry:
                    entry['registration_date'] = datetime.strptime(entry['registration_date'], '%Y/%m/%d')
                    
            final_output.extend(output_with_header)
            distinct_date_values = {d['registration_date'] for d in final_output for key in d}
            date_list = list(distinct_date_values)
            final_date_list.extend(date_list)
            
            try:
                current_page_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "button.page-button-current"))
                )
                next_page_button = current_page_button.find_element(By.XPATH, "./following-sibling::button[contains(@class, 'page-button')]")
                
                next_page_button.click()
                time.sleep(self.__page_wait_time)
                page_count += 1

            except Exception as e:
                self.logger.info(f'Error: {e}')
                self.close_selemium()
        
        final_date_list = list(set(final_date_list))
        historical_prop_info = self.datawh_connector.get_historial_scraped_prop_info_rc(final_date_list)
        for value in final_output:
            value = {k.lower(): v for k, v in value.items()}
            if value not in historical_prop_info:
                updated_final_output.append(value)
        
        self.logger.info(f"{len(updated_final_output)} new records found")

        return updated_final_output
    
    def extract_data_hong_kong_property(self):
        self.open_selenium()
        url = self.web_data_config['website']['hong_kong_property']['url']
        self.get_page(url)
        
        for_rent_checkbox = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//label[@value='L']")))
        self.driver.execute_script("arguments[0].click();", for_rent_checkbox)
        time.sleep(self.__page_wait_time)
        
        total_page_to_extract = self.web_data_config['website']['ricacorp_property']['total_page_to_extract']
        page_count = 0
        final_output = []
        updated_final_output = []
        final_date_list = []
        
        while page_count < total_page_to_extract:
            transaction_list = self.driver.find_elements(By.CLASS_NAME, "sc-qp0umg-8.dnRfau")
            for transaction in transaction_list:
                data = transaction.text.split('\n')
                start_index =2
                end_index = next(i for i, v in enumerate(data) if v.startswith('$'))
                combined = ';'.join(data[start_index:end_index])
                result = [data[0], data[1], combined] + data[end_index:]    
                output_data = {
                    "registration_date": result[0],
                    "address": result[1],
                    "layout": result[2],
                    "price": result[3],
                    "saleable_area": result[4],
                    "price_ft": result[5],
                    "holding_period": result[6]
                }
                for index, entry in output_data.items():
                    if index == 'registration_date':
                        output_data[index] = datetime.strptime(entry, '%d/%m/%y')
                final_output.append(output_data)
                
            distinct_date_values = {d['registration_date'] for d in final_output for key in d}
            date_list = list(distinct_date_values)
            final_date_list.extend(date_list)
            try:
                next_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CLASS_NAME, 'sc-1x45fey-0.sc-onkame-1.cuujaW'))
                )
                next_button.click()
                page_count += 1
                time.sleep(self.__page_wait_time)
                
            except Exception as e:
                self.logger.info(f'Error: {e}')
                self.close_selemium()
                
        final_date_list = list(set(final_date_list))
        historical_prop_info = self.datawh_connector.get_historial_scraped_prop_info_hkp(final_date_list)
        for value in final_output:
            value = {k.lower(): v for k, v in value.items()}
            if value not in historical_prop_info:
                updated_final_output.append(value)
        
        self.logger.info(f"{len(updated_final_output)} new records found")

        return updated_final_output
        
        

    