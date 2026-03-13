import pygetwindow as gw
import pyautogui
import time
import platform
import subprocess
import logging
import coloredlogs
import os
import shutil
from datetime import datetime, timedelta
import math
import easyocr
import sys
import cv2
import re
from eprc_data import detect_text_in_folder

class DownloadEPRCData:
    def __init__(self, buyer_info_pdf_download_path, buyer_info_excel_download_path, system_download_path):
        self.buyer_info_pdf_download_path = buyer_info_pdf_download_path
        self.buyer_info_excel_download_path = buyer_info_excel_download_path
        self.system_download_path = system_download_path
        self.logger = logging.getLogger(__name__)
        coloredlogs.install(level=logging.DEBUG)
    
    def check_and_activate_firefox(self, activate=True):
        
        try:
            # Get all windows with 'Firefox' in the title
            windows = gw.getWindowsWithTitle('EPRC 用戶 | 桌面版 — Mozilla Firefox')
            
            if not windows:
                self.logger.error("No Firefox windows found running in the background.")
                if not activate:
                    return (False, False, False)
                
                try:
                    if platform.system() == "Windows":
                        subprocess.Popen(["firefox"])
                    elif platform.system() == "Darwin":  # macOS
                        subprocess.Popen(["open", "-a", "Firefox"])
                    else:  # Linux
                        subprocess.Popen(["firefox"])
                    time.sleep(5)  # Give it time to launch
                    windows = gw.getWindowsWithTitle('Firefox')
                    if not windows:
                        return (False, False, False)
                except Exception as e:
                    print(f"Failed to launch Firefox: {e}")
                    return (False, False, False)
            
            # At this point, we have at least one Firefox window
            firefox_window = windows[0]  # Take the first Firefox window
            is_running = True
            is_active = firefox_window.isActive
            is_maximized = firefox_window.isMaximized
            
            if activate:
                # Restore if minimized
                if firefox_window.isMinimized:
                    firefox_window.restore()
                
                # Maximize if not already maximized
                if not firefox_window.isMaximized:
                    firefox_window.maximize()
                
                time.sleep(10)
                # # Activate the window
                firefox_window.activate()
                    
                # Update status after activation
                is_active = firefox_window.isActive
                is_maximized = firefox_window.isMaximized
                
                return is_active, is_maximized, firefox_window
        
        except Exception as e:
            self.logger.error(f"Error managing Firefox window: {e}")
            self.logger.error("Stack trace:", exc_info=True)
            return (False, False, False)       

    def get_total_number_of_records(self, output_file_name, output_folder_path, historical_pngs_path):
        width = 1894 - 1720
        height = 207 - 190
        output_file_name = output_file_name + '_captured_region.png'
        target_file = os.path.join(output_folder_path, output_file_name)
        screenshot = pyautogui.screenshot(region=(1740, 190, width, height))
        screenshot.save(target_file)
        
        total_records = detect_text_in_folder(self.logger, target_file, historical_pngs_path=None)
        self.logger.info(total_records)
        
        numbers = []
        for item in total_records[target_file]:
            found_numbers = re.findall(r'Total\s(\d+)', item)
            numbers.extend(found_numbers)
        
        numbers = [int(x) for x in numbers]
        max_number = max(numbers) if numbers else 0
        total_records = max_number    
        return total_records
    
    def check_available_record(self, output_file_name, output_folder_path, historical_pngs_path):
        output_file_name = output_file_name + '_record_checking.png'
        target_file = os.path.join(output_folder_path, output_file_name)
        screenshot = pyautogui.screenshot()
        screenshot.save(target_file)

        record_available = detect_text_in_folder(self.logger, target_file, historical_pngs_path=None)
        extract_text = ' '.join(next(iter(record_available.values())))
        
        if 'cannot be found' in extract_text:
            return False
        else:
            return True
    
    def start_download_data(self, district, language, nature, historical_pngs_path, screenshot_path):
        is_active, is_maximized, firefox_window = self.check_and_activate_firefox(activate=True)
        try:
            if is_active and is_maximized:
                ## move the mouse to the navigation bar on the top
                window_center_x = firefox_window.left + (firefox_window.width // 2)
                window_center_y = firefox_window.top + (firefox_window.height // 9)
                pyautogui.moveTo(window_center_x, window_center_y)
                pyautogui.click()  # Click to ensure focus
                
                time.sleep(10)
                ## move the mouse to the horizontal line that "清除 Clear" is on
                window_center_x = firefox_window.left + (firefox_window.width // 2)
                window_center_y = firefox_window.top + (firefox_window.height // 2.2)
                pyautogui.moveTo(window_center_x, window_center_y)
                pyautogui.click() 
                time.sleep(5)  
                
                ## click the "清除 Clear" button to clear the input field
                for _ in range(2):
                    pyautogui.press('tab')
                    time.sleep(1)
                pyautogui.press('enter')
                
                ## move the mouse to the navigation bar on the top
                window_center_x = firefox_window.left + (firefox_window.width // 2)
                window_center_y = firefox_window.top + (firefox_window.height // 9)
                pyautogui.moveTo(window_center_x, window_center_y)
                pyautogui.click()  # Click to ensure focus
                
                # move the mouse focus to selection bettween "Instrument Date" and "Delivery Date"
                for _ in range(25):
                    pyautogui.press('tab')
                    time.sleep(1)

                pyautogui.press('down')
                    
                
                ## press 'refresh' button to show the date range selector
                pyautogui.press('tab')
                pyautogui.press('enter')
                
                ## select the date range
                pyautogui.press('tab')
                today = datetime.now().date()
                # end_date = today.strftime("%d/%m/%Y")
                # start_date = (today - timedelta(days=7)).strftime("%d/%m/%Y")
                start_date = '28/11/2025'
                end_date = '04/12/2025'

                pyautogui.typewrite(start_date)
                pyautogui.press('tab')
                pyautogui.typewrite(end_date)
                
                ## select 'Usage'
                pyautogui.press('tab')
                pyautogui.press('down')

                ## select 'District'
                for _ in range(2):
                    pyautogui.press('tab')
                    time.sleep(0.5)
                if district == 'Hong Kong':
                    num_of_press_down = 1
                elif district == 'Kowloon':
                    num_of_press_down = 30
                elif district == 'New Territories':
                    num_of_press_down = 60
                
                for _ in range(num_of_press_down):
                    pyautogui.press('down')
                    time.sleep(0.5)
                
                if nature == 'ALL TITLE CHANGE':
                    for _ in range(4):
                        pyautogui.press('tab')
                        time.sleep(1)
                    
                    for _ in range(7):
                        pyautogui.press('down')
                        time.sleep(1)
                
                    ## select 'Search'
                    for _ in range(1):
                        pyautogui.press('tab')
                        time.sleep(1)
                    pyautogui.press('enter')
                
                else:
                    ## select 'Search'
                    window_center_x = firefox_window.left + (firefox_window.width // 2)
                    window_center_y = firefox_window.top + (firefox_window.height // 2.2)
                    pyautogui.moveTo(window_center_x, window_center_y)
                    pyautogui.click() 
                    time.sleep(1)  
                    pyautogui.press('tab')
                    time.sleep(1)
                    pyautogui.press('enter')
                
                ## wait for the result page to load
                time.sleep(5)

                ## get total number of records
                start_date = start_date.replace('/', '_')
                end_date = end_date.replace('/', '_')
                output_file_name = start_date + 'to' + end_date + '_' + district + '_' + nature + '_' + language
                have_records = self.check_available_record(output_file_name, self.buyer_info_pdf_download_path, historical_pngs_path)
                if not have_records:
                    window_center_x = firefox_window.left + (firefox_window.width // 2)
                    window_center_y = firefox_window.top + (firefox_window.height // 9)
                    pyautogui.moveTo(window_center_x, window_center_y)
                    pyautogui.click()
                    
                    for _ in range(6):
                        pyautogui.press('tab')
                        time.sleep(1)
                    pyautogui.press('enter')
                    time.sleep(5)

                    return False
                total_records = self.get_total_number_of_records(output_file_name, self.buyer_info_pdf_download_path, historical_pngs_path)
                number_of_pages = math.ceil(total_records / 30)
                number_of_interation = 0
                
                while True:
                    ## scroll down to the bottom of the page
                    pyautogui.scroll(-1000) 
                    time.sleep(5)
                    ## select "全選本頁 Select this page"
                    window_center_x = firefox_window.left + (firefox_window.width // 7.1)
                    window_center_y = firefox_window.top + (firefox_window.height // 1.2)
                    pyautogui.moveTo(window_center_x, window_center_y)
                    pyautogui.click()
                    for _ in range(12):
                        pyautogui.hotkey('shiftleft', 'tab')
                        pyautogui.sleep(1)  # Click to ensure focus

                    time.sleep(10)

                    pyautogui.press('enter')
                 
                    time.sleep(5)

                    for _ in range(9):
                        pyautogui.press('tab')
                        time.sleep(1)
                    
                    pyautogui.press('space')

                    time.sleep(5)

                    if language == 'Chinese':
                        number_of_tabs_lang = 2
                    elif language == 'English':
                        number_of_tabs_lang = 1
                        
                    for _ in range(number_of_tabs_lang):
                        pyautogui.hotkey('shiftleft', 'tab')
                        time.sleep(1)
                    pyautogui.press('enter')
                    
                    time.sleep(5)
                    
                    pyautogui.click()

                    for _ in range(2):
                        pyautogui.hotkey('ctrl', '-')
                    
                    ## click "列印Print" button
                    window_center_x = firefox_window.left + (firefox_window.width // 1.65)
                    window_center_y = firefox_window.top + (firefox_window.height // 5.3)
                    pyautogui.moveTo(window_center_x, window_center_y)
                    pyautogui.click()
                    time.sleep(20)
                    
                    for _ in range(5):
                        pyautogui.press('tab')
                        time.sleep(1)
                    pyautogui.press('enter')
                    
                    time.sleep(20)
                    
                    ## input output file name
                    
                    pdf_output_file_name = start_date + 'to' + end_date + '_' + district + '_' + nature + '_' + language + '_' + str(number_of_interation) + '.pdf'
                    output_pdf_file_path = os.path.join(self.buyer_info_pdf_download_path, pdf_output_file_name)
                    if not os.path.exists(output_pdf_file_path):
                        pyautogui.typewrite(output_pdf_file_path)
                        time.sleep(5)
                        ## press 'enter' to save the file
                        pyautogui.press('enter')
                        time.sleep(10) 
                    else:
                        self.logger.info(f"{output_pdf_file_path} already exits!")  

                    
                    pyautogui.hotkey('ctrl', '0')
                    time.sleep(1)
                    
                    ## move th mouse to the top of the page
                    window_center_x = firefox_window.left + (firefox_window.width // 2)
                    window_center_y = firefox_window.top + (firefox_window.height // 9)
                    pyautogui.moveTo(window_center_x, window_center_y)
                    pyautogui.click()
                    
                    ## click "返回 Return" button
                    for _ in range(25):
                        pyautogui.press('tab')
                        time.sleep(1)
                    pyautogui.press('enter')
                    time.sleep(5)

                         
                    pyautogui.click()

                    time.sleep(10)

                    if number_of_interation != (number_of_pages - 1):
                        ## scroll down back to the bottom of the page
                        number_of_interation += 1
                        pyautogui.scroll(-1000)
                        window_center_x = firefox_window.left + (firefox_window.width // 7.1)
                        window_center_y = firefox_window.top + (firefox_window.height // 1.2)
                        pyautogui.moveTo(window_center_x, window_center_y)
                        pyautogui.click()
                        for _ in range(12):
                            pyautogui.hotkey('shiftleft', 'tab')
                            pyautogui.sleep(1)  # Click to ensure focus
                        pyautogui.press('enter')

                        for _ in range(4):
                            pyautogui.press('tab')
                            pyautogui.sleep(1)
                        pyautogui.press('enter')

                        time.sleep(5)
                        pyautogui.scroll(1000)
                    
                    else:
                        pyautogui.scroll(-1000)
                        self.logger.info(f"Start downloading Excel for {district}_{language}_{nature}")
                        self.start_download_excel(district, language, nature, screenshot_path)
                        self.logger.info(f"Finish downloading Excel for {district}_{language}_{nature}")
                        pyautogui.scroll(1000)
                        window_center_x = firefox_window.left + (firefox_window.width // 2)
                        window_center_y = firefox_window.top + (firefox_window.height // 9)
                        pyautogui.moveTo(window_center_x, window_center_y)
                        pyautogui.click()
                        
                        for _ in range(6):
                            pyautogui.press('tab')
                            time.sleep(1)
                        pyautogui.press('enter')
                        time.sleep(10)
                        break
                return True          
            else:
                self.logger.error("Firefox found but failed to activate/maximize properly.")
        
        except Exception as e:
            self.logger.error(e)
            self.logger.error("Stack trace:", exc_info=True)
            sys.exit()
            
    def start_download_excel(self, pid, language, nature, screenshot_path):
        is_active, is_maximized, firefox_window = self.check_and_activate_firefox(activate=True)
                
        reader = easyocr.Reader(['en'])
        
        screenshot_file_name = str(pid) + '_' + language + '_' + nature +'.png'
        screenshot_path = os.path.join(screenshot_path, screenshot_file_name)
                                       
        screenshot = pyautogui.screenshot()
        screenshot.save(screenshot_path)

        image = cv2.imread(screenshot_path)

        results = reader.readtext(image)

        target_value = 'Select all'

        # Assume the screenshot was taken from this screen region
        screen_x = 100  # Top-left X coordinate of the screenshot on the screen
        screen_y = 200  # Top-left Y coordinate of the screenshot on the screen

        for (bbox, text, confidence) in results:
            if target_value in text.strip():
                # Extract the bounding box coordinates
                (top_left, top_right, bottom_right, bottom_left) = bbox
                x = int(top_left[0])  # X coordinate of the top-left corner
                y = int(top_left[1])  # Y coordinate of the top-left corner

                # Convert to screen coordinates
                screen_text_x = screen_x + x
                screen_text_y = screen_y + y

                self.logger.info(f"Found '{target_value}' at screen coordinates: ({screen_text_x}, {screen_text_y})")

                # Move the mouse to the screen coordinates
                pyautogui.moveTo(screen_text_x - 110, screen_text_y - 188)
                pyautogui.click()
                break
       
        pyautogui.scroll(-1000)
        window_center_x = firefox_window.left + (firefox_window.width // 7.1)
        window_center_y = firefox_window.top + (firefox_window.height // 1.2)
        pyautogui.moveTo(window_center_x, window_center_y)
        pyautogui.click()
        for _ in range(3):
            pyautogui.hotkey('shiftleft', 'tab')
            pyautogui.sleep(1)  # Click to ensure focus
        pyautogui.press('enter')

        time.sleep(10)

        download_excel_file_name = os.path.join(self.system_download_path, 'Report.xls')
        new_download_excel_file_name = os.path.join(self.system_download_path, 'Report_' + str(pid) + '_' + nature + '.xls')
        self.logger.info("Start renaming report file")
        os.rename(download_excel_file_name, new_download_excel_file_name)
        self.logger.info("Finish renaming report file")
        
        if not os.path.exists(os.path.join(self.buyer_info_excel_download_path, 'Report_' + str(pid) + '_' + nature + '.xls')):
            shutil.move(new_download_excel_file_name, self.buyer_info_excel_download_path)
        else:
            os.remove(new_download_excel_file_name)
            
        pyautogui.click()
        time.sleep(10)
        return self.buyer_info_excel_download_path
        # else:
        #     self.logger.error("Firefox found but failed to activate/maximize properly.")
                

