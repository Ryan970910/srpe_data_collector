import logging
import pandas as pd
import numpy as np
import time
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
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from webdriver_manager.firefox import GeckoDriverManager
from providers.srpe_orm import *
from providers import DatawhConnector
from datetime import date, timedelta
from pathlib import Path
from selenium.common.exceptions import TimeoutException



class LovePdfAutomator:
    def __init__(self, web_data_config: Dict, logger: Logger, datawh_connector: DatawhConnector, notification: Notification=None):
        self.driver = None
        # self.logger = logging.getLogger(__name__)
        self.logger = logger
        self.web_data_config = web_data_config
        self.datawh_connector = datawh_connector
        self.notification = notification
        self.browser_options = Options()
        self.browser_path = None
        self.browser_name = self.web_data_config['selenium']['driver'].lower() if self.web_data_config else None
        
        self.__step_wait_time = self.web_data_config['selenium']['web_browser']['step_wait_time'] if self.web_data_config else None
        self.__page_wait_time = self.web_data_config['selenium']['web_browser']['page_wait_time'] if self.web_data_config else None       
        self.__page_max_wait_time = self.web_data_config['selenium']['web_browser']['page_max_wait_time'] if self.web_data_config else None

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
            self.browser_options.set_preference("dom.webdriver.enabled", False)
            self.browser_options.set_preference("useAutomationExtension", False)
            self.browser_options.set_preference("general.useragent.override", "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0")
            self.browser_options.set_preference("dom.webnotifications.enabled", False)
            self.browser_options.set_preference("dom.push.enabled", False)
            self.browser_options.set_preference("profile", r'C:\Users\ryanchen\AppData\Local\Mozilla\Firefox\Profiles\spugebtw.default-release')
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
    
    
    def open_love_pdf(self):
        # collect today's PDFs
        today = date.today()
        root = Path(r"\\shknapsvm03\corpi\COMMON\To Operation Team\1st hand property update\website\srpe.gov.hk").resolve()
        output_pdfs = []
        for parent in root.iterdir():
            if not parent.is_dir():
                continue
            price_list = parent / "price_list"
            if not price_list.is_dir():
                continue
            if date.fromtimestamp(price_list.stat().st_mtime) != today:
                continue
            pdfs = [
                f for f in price_list.iterdir()
                if f.is_file() and f.suffix.lower() == ".pdf" and date.fromtimestamp(f.stat().st_mtime) == today
            ]
            output_pdfs.extend(pdfs)

        processed_pdf_files = []
        url = "https://www.ilovepdf.com/pdf_to_excel"
        max_retries_per_file = 3

        def restart_browser():
            try:
                if getattr(self, "driver", None):
                    try:
                        self.driver.quit()
                    except Exception:
                        pass
            finally:
                self.open_selenium()
                time.sleep(getattr(self, "_M__step_wait_time", getattr(self, "__step_wait_time", 1)))
                self.get_page(url)

        # initial open
        restart_browser()

        for pdf_file in output_pdfs:
            retries = 0
            while retries < max_retries_per_file:
                try:
                    pdf_path = str(pdf_file.resolve())
                    remark_path = str(pdf_file.parent) + '\\remark'
                    self.logger.info(f"Processing: {pdf_path}")

                    # wait for file input and upload
                    file_input = WebDriverWait(self.driver, 30).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
                    )
                    file_input.send_keys(pdf_path)

                    # click one sheet
                    one_sheet_button = WebDriverWait(self.driver, 90).until(
                        EC.element_to_be_clickable(
                            (By.XPATH, "//div[text()='One sheet']/parent::li")
                        )
                    )
                    one_sheet_button.click()
                    # wait for convert button to become clickable
                    convert_button = WebDriverWait(self.driver, 90).until(
                        EC.element_to_be_clickable((By.ID, "processTask"))
                    )
                    convert_button.click()

                    # wait for download button (processing can take time)
                    download_button = WebDriverWait(self.driver, 180).until(
                        EC.element_to_be_clickable((By.XPATH, "//a[contains(., 'Download EXCEL')]"))
                    )
                    download_button.click()

                    # navigate back to tool to process next file
                    try:
                        back_button = WebDriverWait(self.driver, 30).until(
                            EC.element_to_be_clickable((By.XPATH, "//a[@title='Back to PDF to Excel']"))
                        )
                        back_button.click()
                    except TimeoutException:
                        # if back button not found, reload tool page
                        self.get_page(url)

                    processed_pdf_files.append({'remark_path': remark_path, 'file_name':pdf_file.stem})

                    # if all processed, we can stop early
                    if len(processed_pdf_files) == len(output_pdfs):
                        return processed_pdf_files

                    break  # current file done

                except TimeoutException:
                    # restart the browser and try again for the same file
                    retries += 1
                    self.logger.warning(f"Timeout while processing '{pdf_file.name}', retry {retries}/{max_retries_per_file} - restarting browser.")
                    restart_browser()
                except Exception as e:
                    # any other unexpected issue: restart and retry
                    retries += 1
                    self.logger.warning(f"Error '{e}' while processing '{pdf_file.name}', retry {retries}/{max_retries_per_file} - restarting browser.")
                    restart_browser()

            # if exceeded retries, move on to next file (optional: log failure)
            if retries >= max_retries_per_file:
                self.logger.error(f"Failed to process '{pdf_file.name}' after {max_retries_per_file} retries.")
        self.close_selemium()
        return processed_pdf_files
