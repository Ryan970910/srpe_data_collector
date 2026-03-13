import random
import re
import string 
from bs4 import BeautifulSoup
from datetime import datetime

REGEX_SPACING_CHAR_TO_SINGLE_SPACE = '[\t\r\n\v ]+'

def parse_value_for_compare(value):
    if isinstance(value, datetime):
        value = value.strftime("%Y-%m-%d %H:%M:%S")
    else: 
        value = str(value)
    return value            

def wrap_2_char_random(text):
    chars = list(text)
    max_len_text = len(text)-2
    rand_pos_1 = random.randint(1,max_len_text) 
    rand_pos_2 = random.randint(1,max_len_text)     
    if (rand_pos_1 > rand_pos_2):
        rand_pos_1, rand_pos_2 = rand_pos_2, rand_pos_1
    if (rand_pos_2==rand_pos_1):
        if rand_pos_1 < max_len_text:
            rand_pos_2 = rand_pos_1+1 
        else:
            rand_pos_2 = rand_pos_1-1 
    chars.insert(rand_pos_1, chars.pop(rand_pos_2))
    chars.insert(rand_pos_2, chars.pop(rand_pos_1+1))
    
    return ''.join(chars)

def insert_char(text, spec_char, index):
    res = text[:index] + spec_char + text[index:]
    return res

def rand_format_phone_number(calling_code, local_phone_no):
    phone_no = ''
    if (int(random.uniform(1,10))==2):
        phone_no = calling_code + local_phone_no
    elif (int(random.uniform(1,10))==3):        
        phone_no = '(' + calling_code + ')' + local_phone_no
    elif (int(random.uniform(1,10))==4):        
        phone_no = '+' + calling_code + local_phone_no
    else:        
        phone_no = '+' + calling_code + local_phone_no
    return phone_no        

def clean_html(raw_html):
    res = BeautifulSoup(raw_html, "lxml").text
    for regex in ['^\r\n\t', '^\n\t', '\n$']:
        res = re.sub(regex, '', res)
        
    res = re.sub(REGEX_SPACING_CHAR_TO_SINGLE_SPACE, ' ', res)        
    
    return res

def check_empty_str(value):
    return value is None or value.strip() == ''

# for  ；丶。  12734 = ，
CID_SYMBOL_MAPPING = {740:12290, 28859:65292}

def cid_to_char(cid_char, dev_id=None):
    # resource from this link
    # https://www.zhihu.com/question/55063377
    
    # 28860 -> ；
    
    map_value, map_key_index = None, 0
    cid_char_ord = int(re.findall(r'\(cid\:(\d+)\)', cid_char)[0])
    
    if dev_id == 6766:    
        if cid_char_ord in CID_SYMBOL_MAPPING:
            map_value = CID_SYMBOL_MAPPING[cid_char_ord]
        elif int(cid_char_ord) <= 1000:
            map_key_index = 11550        
        elif int(cid_char_ord) < 28859:
            map_key_index = 12376
        else:
            map_key_index = 36433            
    # for koko hill -197?
        # map_key_index = -197                    
                
        
    return chr(max(0, cid_char_ord + map_key_index) if map_value is None else chr(map_value))

def correct_cid_char_pattern(text, dev_id):
    if check_empty_str(text):
        return None
    
    match_cid = re.findall(r'\(cid\:\d+\)', text)
    if match_cid is not None:
        for cid in match_cid: 
            text=text.replace(cid, cid_to_char(cid, dev_id))                
    
    return text

def correct_unicode_char_pattern(text):
    if check_empty_str(text):
        return None
    
    match_uid = re.findall(r'\\u[a-z0-9]{4}', text)
    if match_uid is not None:
        for cid in match_uid: 
            text=text.replace(cid, cid_to_char(cid))                
    
    return text

def is_subset(dict1, dict2):
    # Convert keys of both dictionaries to lowercase
    dict1_lower = {k.lower(): v for k, v in dict1.items()}
    dict2_lower = {k.lower(): v for k, v in dict2.items()}
    
    return all(item in dict2_lower.items() for item in dict1_lower.items())