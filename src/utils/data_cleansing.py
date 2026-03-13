import re
import string

from opencc import OpenCC
import json
import traceback
import numpy as np
import pandas as pd

REGEX_CHINESE_CHAR_EXIST = r'[\u4e00-\u9fa5]+'

ENGLISH_NAME_SPECIAL_CHAR_1 = '!"#$%&\'()*+./<=>?@[\\]^_`{|}~'
ENGLISH_NAME_SPECIAL_CHAR_N_DIGIT = '!"#$%&\'()*+./<=>?@[\\]^_`{|}~0123456789'
REG_NUMERIC = '0123456789'
REGEX_CHAR_TO_SPACE = '[;:,-]'
REGEX_SPACING_CHAR_TO_SINGLE_SPACE = '[\t\r\n\v ]+'
REGEX_PHONE_NUMBER_COUNTRY_CODE_SEPS = ('^(\d+)\-(\d+)$', '^\((\d+)\)(\d+)$')
REGEX_OTHER = '^\D*(?P<country_code>\d+)\D*(?P<local_phone_no>\d+)$'

# source : https://github.com/VincentSit/ChinaMobilePhoneNumberRegex
REGEX_PHONE_NUMBER_MATCH_CN = '^(?:\+?86)?1(?:3\d{3}|5[^4\D]\d{2}|8\d{3}|7(?:[235-8]\d{2}|4(?:0\d|1[0-2]|9\d))|9[0-35-9]\d{2}|66\d{2})\d{6}$'
REGEX_PHONE_NUMBER_MATCH_CN_INVALID = '^(?:\+?86)?1(?:3\d{3}|5[^4\D]\d{2}|8\d{3}|7(?:[235-8]\d{2}|4(?:0\d|1[0-2]|9\d))|9[0-35-9]\d{2}|66\d{2})(\d{5}|\d{7,8})$'

REGEX_PHONE_NUMBER_CLEAN = r'[^0-9+\-\(\)]'
REGEX_PHONE_NUMBER_CLEAN_ALL = r'[^0-9]'
REGEX_EMAIL_CLEAN = '[\t\r\n\v ]+'
REGEX_PHONE_NUMBER_MATCH_HK = '^\D*\d{8}$'
REGEX_NUMBER_ONLY = '[^0-9]'
REGEX_PHONE_NUMBER_HK_HYPHEN = '^(?P<phone_no>\d{4}-\d{4})$'
REGEX_PHONE_NUMBER_HK_HYPHEN_2 = '^(?P<phone_no>\d{4}-\d{4})\d{5}-\d{5}'
REGEX_PHONE_NUMBER_HK_ZERO_EXT = '^(?P<part_1>\d{4})[- ]?(?P<part_2>\d{4})[- ]00000$'
REGEX_PHONE_NUMBER_EMPTY = '^[0]{4}[- ]?[0]{4}[- ]00000$'
REGEX_PHONE_NUMBER_EMPTY_2 = '^[0]{1,}$'
REGEX_PHONE_NUMBER_EMPTY_3 = '^(8|9){8,}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_2 = '^0(?P<phone_no>\d{8})[0]{5}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_3 = '^[0]{6}(?P<phone_no>\d{8})[0]{5}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_4 = '^(?P<phone_no>\d{8})[0]{5,6}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_5 = '^(?P<phone_no>\d{9})[0]{5}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_6 = '^(?P<phone_no>\d{4}-\d{4})[0]{4,}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_7 = '^(?P<phone_no>\d{2}-\d{6})[0]{4,}$'
REGEX_PHONE_NUMBER_HK_ZERO_EXT_8 = '^(?P<phone_no>\d{3}-\d{5})[0]{4,}$'
REGEX_PHONE_NUMBER_EXTRACT_PHONE = '^[0-9] (?P<phone_no>\d{8,9})$'
REGEX_PHONE_NUMBER_HK_EXTRACT = '\b[0-9]{4}[-. ]?[0-9]{4}\b'
# REGEX_PHONE_NUMBER_HK_EXTRACT_TWO = r'^[ ]*(?:[ \/,]|or){0,1}[ ]*(\d{4}[ -]?\d{3,})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{3,})[ /]?$'
# settle 2387XXXX(AM) 2387XXX too
REGEX_PHONE_NUMBER_HK_EXTRACT_TWO = r'^[ ]*(?:[ \/,]|or){0,1}[ ]*(\d{4}[ -]?\d{3,})[ ]*(?:[ \/,]|or|[A-Z\(\)]*\))[ ]*(\d{4}[ -]?\d{3,})[ /]?$'
REGEX_PHONE_NUMBER_HK_EXTRACT_TWO_2 = r'^[ ]*(?:[ \/,]|or){0,1}[ ]*(\d{4}[ -]?\d{3,})[ ]*(?:[ \/,]|or|[A-Z\(\)]*\))[ ]*(\d{4}[ -]?\d{3,})[ /]?-\d{2,4}$'
REGEX_PHONE_NUMBER_HK_EXTRACT_TWO_3 = r'^(\d{8})(\d{8})$'
# REGEX_PHONE_NUMBER_HK_EXTRACT_TWO = r'^[ ]*(?:[ \/,]|or){0,1}[ ]*(\d{4}[ -]?\d{4})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{4})$'
# REGEX_PHONE_NUMBER_HK_EXTRACT_TWO = r'^(\d{4}[ -]?\d{4})[ /,](\d{4}[ -]?\d{4})$'
REGEX_PHONE_NUMBER_HK_EXTRACT_THREE = r'[ ]*(?:[ \/,]|or){0,1}[ ]*^(\d{4}[ -]?\d{3,})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{3,})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{3,})$'
# REGEX_PHONE_NUMBER_HK_EXTRACT_THREE = r'[ ]*(?:[ \/,]|or){0,1}[ ]*^(\d{4}[ -]?\d{4})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{4})[ ]*(?:[ \/,]|or)[ ]*(\d{4}[ -]?\d{4})$'
# REGEX_PHONE_NUMBER_HK_EXTRACT_THREE = r'^(\d{4}[ -]?\d{4})[ /,](\d{4}[ -]?\d{4})[ /,](\d{4}[ -]?\d{4})$'
# REGEX_PHONE_NUMBER_HK_EXTRACT_OR = r'^(\d{4}[ -]?\d{4})[ ]+or[ ]+(\d{4}[ -]?\d{4})$'
REGEX_PHONE_NUMBER_PAGER_1 = r'^(?P<phone_no>7\d{6,})[ ]*(?:call|page|#|p|ext|a|ac|c|a\/c)[ ]*(?P<ac_no>\d{2,})'
REGEX_PHONE_NUMBER_PAGER_2 = r'^(?P<phone_no>7\d{6,})[ ]*[-\(][ ]*(?P<ac_no>\d{2,})'
REGEX_PHONE_NUMBER_PAGER_3 = r'^(?P<phone_no>7\d{7})[ ]*(?P<ac_no>\d{2,5})$'
REGEX_PHONE_NUMBER_PAGER_4 = r'^(?P<phone_no>7\d{6,})[ ]*\([ ]*(?P<ac_no>\d{2,})[ ]*\)'
REGEX_PHONE_NUMBER_PAGER_5 = r'^852-(?P<phone_no>7\d{6,})[ ]*(?:call|page|#|p|ext|a|ac|c|a\/c)[ ]*(?P<ac_no>\d{2,})'
REGEX_PHONE_NUMBER_EXTENSION_1 = r'^(?P<phone_no>\d{8})[ (]*(?:ext|ext\.)[ ]*(?P<ext>\d{2,})[ )]*'
# REGEX_PHONE_NUMBER_EXTENSION_1 = r'^(?P<phone_no>\d{8})[ (]*(?:ext)[ ]*(?P<ext>\d{2,})[ )]*'
# REGEX_PHONE_NUMBER_EXTENSION_1b = r'^(?P<phone_no>\d{8})[ (]*(?:ext\.)[ ]*(?P<ext>\d{2,})[ )]*'
REGEX_PHONE_NUMBER_EXTENSION_2 = r'^852-(?P<phone_no>\d{8})[ (]*(?:ext)[ ]*(?P<ext>\d{2,})[ )]*'
# REGEX_PHONE_NUMBER_EXTENSION_1 = r'^(?P<phone_no>\d{7,8})[ (]*(?:ext)[ ]*\((?P<ext>\d{2,})[ )]*'
REGEX_PHONE_NUMBER_EXTENSION_3 = r'^(?P<phone_no>\d{8})[ (](?P<ext>\d{2,})[ )]*'
REGEX_PHONE_NUMBER_EXTENSION_4 = r'^(?P<phone_no>\d{8,9})[-xc](?P<ext>\d{2,})'
# for handling leading zero with C 000564545C1235
REGEX_PHONE_NUMBER_EXTENSION_6 = r'^(?P<phone_no>\d{6,7})[-xc](?P<ext>\d{2,})'
# REGEX_PHONE_NUMBER_EXTENSION_5 = r'^(?P<phone_no>2\d{7})0(?P<ext>\d{4})$'
# REGEX_PHONE_NUMBER_EXTENSION_5 = r'^(?P<phone_no>[28]\d{7})(?P<ext>\d{5})$'
REGEX_PHONE_NUMBER_EXTENSION_5 = r'^(?P<phone_no>(2\d{7}|8[0-57-9]\d{6}))(?P<ext>\d{5})$'
REGEX_PHONE_NUMBER_HK_MOBILE_1 =  r'^(?P<phone_no>\d{8})-1357$'
REGEX_PHONE_NUMBER_HK_MOBILE_2 =  r'^1357-(?P<phone_no>\d{7,8})$'
REGEX_PHONE_NUMBER_HK_MOBILE_3 =  r'^1NSP-(?P<phone_no>\d{7,8})$'
REGEX_PHONE_NUMBER_HK_IDD =  r'^0060-(?P<phone_no>\d{7,})$'
REGEX_PHONE_NUMBER_FOR_PHONE_TYPE = r'^(?P<phone_no>\d{8})[ ]{0,1}'
REGEX_PHONE_NUMBER_ABNORMAL_SUFFIX =  r'^(?P<phone_no>\d{6,})(?:-| ){1,}\d{1,}$'
REGEX_PHONE_NUMBER_CHINA_REGION_PARTIAL = r'^(?P<area_code>\d{3})-(?P<phone_no>\d{3,5}[-]?\d{3,5})$'
REGEX_PHONE_NUMBER_CHINA_REGION_PARTIAL_2 = r'^\(0{0,1}(?P<area_code>\d{3})\)(?P<phone_no>\d{3,4}(?:[-]?)\d{3,4})$'

REGEX_INTERNATIONAL_PHONE_FORMAT_SPECIAL = '^\+0{1,3}(?P<country_code>\d{2,5})[ -](?P<phone_no>\d{8,})$'

REGEX_REFUSED_DATE = r'^REFUSE'
REGEX_EMAIL = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
REGEX_EMAIL_2 = r'^[a-z0-9]+[\._]?[a-z0-9]+[@]\w+[.]\w{2,3}$'
REGEX_HKID = r'^[A-Z]{1,2}[0-9]{6}\([0-9A]\)$'
REGEX_HKID_2 = r'^[A-Z]{1,2}[0-9]{6}$'

PHONE_COUNTRY_HK = '852'
PHONE_COUNTRY_MACAU = '853'
PHONE_COUNTRY_CN = '86'
PHONE_NUMBERS_REGION_HK = 'HK'
PHONE_NUMBERS_REGION_CN = 'CN'
PHONE_NUMBER_FORMAT = '{country_code}-{local_phone_no}'
PHONE_NUMBER_STANDARD_FORMAT = '+{country_code} {local_phone_no}'
PHONE_NUMBER_PAGER_FORMAT = '{country_code}-{local_phone_no} call {ac_no}'
PHONE_NUMBER_EXTENSION_FORMAT = '{country_code}-{local_phone_no} ext {ext}'

PHONE_TYPE_MOBILE = 'mobile'
PHONE_TYPE_MOBILE_OR_PAGER = 'mobile_or_pager'

REASON_PN_CLEAN_EMPTY = '01'
REASON_PN_CLEAN_EMPTY_PATTERN = '02'
REASON_PN_CLEAN_PAGER_PATTERN = '03'
REASON_PN_CLEAN_EXTENSION_PATTERN = '04'
REASON_PN_CLEAN_LAST_5_DIGIT_ZERO = '05'
REASON_PN_CLEAN_DISPLAY_PHONE_NO = '06'
REASON_PN_CLEAN_HK_IDD = '07'
REASON_PN_CLEAN_HYPHEN_PATTERN = '08'
REASON_PN_CLEAN_SPECIAL_CHAR = '09'
REASON_PN_CLEAN_GET_FIRST_PHONE_NO = '10'
REASON_PN_CLEAN_ABNORMAL_STRING_LENGTH = '11'
REASON_PN_CLEAN_REMOVE_EMAIL = '12'
REASON_PN_CLEAN_REMOVE_HKID = '13'
REASON_PN_CLEAN_REMOVE_REFUSED = '14'
REASON_PN_INVALID_PHONE_COUNTRY = '15'
REASON_PN_MULTIPLE_PHONE_NO = '16'
REASON_PN_INVALID_PHONE_NO = '17'
REASON_PN_ABNORMAL_SUFFIX = '18'
REASON_PN_REREFORMAT = '50'

REASON_PN_CLEAN_EMPTY_DESC = 'Empty Field after cleansed'
REASON_PN_CLEAN_EMPTY_PATTERN_DESC = 'Remove Empty Phone Pattern e.g 00000000 00000'
REASON_PN_CLEAN_PAGER_PATTERN_DESC = 'Pager Pattern'
REASON_PN_CLEAN_EXTENSION_PATTERN_DESC = 'Extension Pattern'
REASON_PN_CLEAN_LAST_5_DIGIT_ZERO_DESC = 'Extract Phone No from Zero/Pattern e.g. 91234567-00000/09123456700000/13612312312000/3 91233124'
REASON_PN_CLEAN_DISPLAY_PHONE_NO_DESC = 'Phone prefix/suffix 1357'
REASON_PN_CLEAN_HK_IDD_DESC = 'HK IDD 0060'
REASON_PN_CLEAN_HYPHEN_PATTERN_DESC = 'Hyphen pattern e.g. 9123-3456'
REASON_PN_CLEAN_SPECIAL_CHAR_DESC = "Remove non-digit char e.g. abcd [!@#$"
REASON_PN_CLEAN_GET_FIRST_PHONE_NO_DESC = 'Get First Phone No before "/"'
REASON_PN_CLEAN_ABNORMAL_STRING_LENGTH_DESC = 'Abnormal long phone number'
REASON_PN_CLEAN_REMOVE_EMAIL_DESC = 'Removed as it is Email'
REASON_PN_CLEAN_REMOVE_HKID_DESC = 'Removed as it is HKID'
REASON_PN_CLEAN_REMOVE_REFUSED_DESC = 'Removed as REFUSE keyword'
REASON_PN_INVALID_PHONE_COUNTRY_DESC = "Invalid Phone Country"
REASON_PN_INVALID_PHONE_NO_DESC = 'Invalid Phone Number'
REASON_PN_MULTIPLE_PHONE_NO_DESC = "Multiple phone number exist"
REASON_PN_ABNORMAL_SUFFIX_DESC = 'Remove abnormal suffix e.g. 91354545-883'
REASON_PN_REREFORMAT_DESC = "Reformat phone number format"

REASONS_CLEANSING_PHONE_NO = {
    REASON_PN_CLEAN_EMPTY: REASON_PN_CLEAN_EMPTY_DESC,    
    REASON_PN_CLEAN_EMPTY_PATTERN: REASON_PN_CLEAN_EMPTY_PATTERN_DESC,
    REASON_PN_CLEAN_PAGER_PATTERN: REASON_PN_CLEAN_PAGER_PATTERN_DESC,
    REASON_PN_CLEAN_EXTENSION_PATTERN: REASON_PN_CLEAN_EXTENSION_PATTERN_DESC,
    REASON_PN_CLEAN_LAST_5_DIGIT_ZERO: REASON_PN_CLEAN_LAST_5_DIGIT_ZERO_DESC,
    REASON_PN_CLEAN_DISPLAY_PHONE_NO: REASON_PN_CLEAN_DISPLAY_PHONE_NO_DESC,
    REASON_PN_CLEAN_HK_IDD: REASON_PN_CLEAN_HK_IDD_DESC,
    REASON_PN_CLEAN_HYPHEN_PATTERN: REASON_PN_CLEAN_HYPHEN_PATTERN_DESC,
    REASON_PN_CLEAN_SPECIAL_CHAR: REASON_PN_CLEAN_SPECIAL_CHAR_DESC,
    REASON_PN_CLEAN_GET_FIRST_PHONE_NO: REASON_PN_CLEAN_GET_FIRST_PHONE_NO_DESC,
    REASON_PN_CLEAN_ABNORMAL_STRING_LENGTH: REASON_PN_CLEAN_ABNORMAL_STRING_LENGTH_DESC,
    REASON_PN_CLEAN_REMOVE_EMAIL: REASON_PN_CLEAN_REMOVE_EMAIL_DESC,
    REASON_PN_CLEAN_REMOVE_HKID: REASON_PN_CLEAN_REMOVE_HKID_DESC,
    REASON_PN_CLEAN_REMOVE_REFUSED: REASON_PN_CLEAN_REMOVE_REFUSED_DESC,
    REASON_PN_INVALID_PHONE_COUNTRY: REASON_PN_INVALID_PHONE_COUNTRY_DESC,
    REASON_PN_MULTIPLE_PHONE_NO: REASON_PN_MULTIPLE_PHONE_NO_DESC,
    REASON_PN_INVALID_PHONE_NO: REASON_PN_INVALID_PHONE_NO_DESC,
    REASON_PN_ABNORMAL_SUFFIX: REASON_PN_ABNORMAL_SUFFIX_DESC
}

KEY_IDENTIFIER_TYPE_PHONE = 'phone'
KEY_IDENTIFIER_TYPE_EMAIL = 'email'  

VALID_COUNTRY_CODE_MOBILE_EX_CHINA_REGION = ['853','886','1','44','60','61','64','65','81','82']


# https://github.com/cnmade/py-cn-phone-area-code/blob/master/py_cn_phone_area_code/__init__.py
PHONE_NUMBER_AREA_CODE_REGION_PARTIAL = ('750','755','760','762','766','769','775')

def dict_to_series(dict):
    return pd.Series(dict.values(), dict.keys())

def is_none_or_empty_string(value):
    try:
        if isinstance(value, float):
            if np.isnan(value):
                return True
        elif isinstance(value, str):
            return len(value.strip()) == 0
        else:
            return value == None
    except Exception as error:        
        print(f'error: {error}, value: {value}')

def sort_space_string(value):
    if is_none_or_empty_string(value):
        return value

    l = value.split(' ')
    l.sort()
    return ''.join(l)


def clean_text(value, remove_chars, change_upper_case):
    if is_none_or_empty_string(value):
        return value

    try:
        if (change_upper_case):
            value = value.upper()
        chars = re.escape(remove_chars)
        value = re.sub(r'['+chars+']', '', value)
        value = value.strip()
    except Exception as err:
        print(f'error: {err}, value: {value}')
                
    return value


def clean_wo_space(value):
    if value == None:
        return None

    # set upper case
    value = value.upper()
    # add space to punctuation for further replace
    value = clean_text(value, string.punctuation + ' ' + REG_NUMERIC, True)
    return value


def clean_w_space(value):
    if value == None:
        return None

    try:
        value = value.upper()
        
        value = clean_text(value, ENGLISH_NAME_SPECIAL_CHAR_N_DIGIT, True)
        value = re.sub(REGEX_CHAR_TO_SPACE, ' ', value)
        value = re.sub(REGEX_SPACING_CHAR_TO_SINGLE_SPACE, ' ', value)
        value = value.strip()
    except Exception as err:
        print(f'error: {err}, value: {value}')
        
    return value


def clean_add_space(value):
    value = clean_wo_space(value)
    return ' '.join([char for char in value]) if (value != None) else None

def union_list(lst1, lst2):
    return list(set(lst1) | set(lst2))

def sort_chn_string(value):
    if is_none_or_empty_string(value):
        return value
    value = clean_add_space(value)
    return sort_space_string(value)


def convert_tc_to_sc(value, open_cc=None):
    if is_none_or_empty_string(value):
        return value

    if open_cc is None:
        open_cc = OpenCC('t2s')
        
    sc_value = value
    try:
        sc_value = open_cc.convert(value)
    except Exception as err:
        print(f'error: {err}, value: {value}')

    return sc_value

def append_invalid_phone_to_fix_reason(phone_fix_reason, phone_country, phone_type):
    invalid_phone_reason = phone_country == PHONE_COUNTRY_HK and phone_type == 'none'
    invalid_phone_reason_json_str = f'{{"{REASON_PN_INVALID_PHONE_NO}":"Y"}}' if phone_country == PHONE_COUNTRY_HK and phone_type == 'none' else ''
    if phone_country is None and phone_type is None:
        return phone_fix_reason
    
    if not is_none_or_empty_string(phone_fix_reason):
        # only append invalid phone reason if not exist phone fix reason json
        if (REASON_PN_INVALID_PHONE_NO not in phone_fix_reason) and (invalid_phone_reason):
            dict = json.loads(phone_fix_reason)
            dict[REASON_PN_INVALID_PHONE_NO] = 'Y'
            reason_str = json.dumps(dict).replace(' ','')
            return reason_str
        else:
            return phone_fix_reason
    else:
        return invalid_phone_reason_json_str   