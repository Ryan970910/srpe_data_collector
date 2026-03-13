import os
import re
import json
import pandas as pd
import enchant
import zhon.pinyin
from .data_cleansing import is_none_or_empty_string
import zhconv

COUNTRY_CODE_COMPANY = 'COMP'
COUNTRY_CODE_HK = 'HK'
COUNTRY_CODE_CN = 'CN'
COUNTRY_CODE_JP = 'JP'
COUNTRY_CODE_NA = 'N/A'

class NamePinyin:
    __FILE_NAME_DICT = 'name_dict.xlsx'
    __FILE_NAME_DICT_SHEET_HKGOV_PINYIN = 'hkgov_pinyin'
    __FILE_NAME_EN_JP_PINYIN_DICT = 'en_jp_dict.txt'
    __FILE_NAME_EN_US_CUST_DICT = 'en_us_cust_dict.txt'
    
    __NAME_COMPANY = ('LTD','COMPANY','LIMITED','TECH','TECHNOLOGY','INVESTMENT','AGENT','REAL ESTATE','GROUP',
        'HOLDINGS','ACCOUNTING FIRMS','FIRMS','FIRM','CORPORATION','HONG KONG','INTERNATIONAL',
        '公司','有限','集團','企業','投資','地產','房地產','科技','會計事務所','律師事務所','國際')
    
    __NAME_MS_MY_CHINESE_LAST_NAME = (
        'AN','ANG','AU','AU-YONG','AUN','AW',
        'BAI','BAN','BOK','BONG',
        'CH\'NG','CHA','CHAI','CHAM','CHAN','CHANG','CHEAH','CHEAM','CHEE','CHEN','CHENG','CHEOK','CHEONG','CHEW','CHIA','CHIAM','CHIANG',
        'CHIENG','CHIEW','CHIN','CHING','CHONG','CHOONG','CHOU','CHOW','CHOY','CHU','CHUA','CHUAH','CHUNG',
        'DEE','DIE','DING',
        'EE','EN','ENG','ER','EWE',
        'FAM','FAN','FANG','FENG','FOO','FOONG',
        'GAN','GAO','GEE','GNAI','GO','GOH','GONG','GUAN','GUN',
        'H\'NG','HANG','HAO','HAW','HEE','HENG','HEW','HIEW','HII','HO','HOO','HONG','HOOI','HUI',
        'JONG',
        'KAM','KANG','KAR','KEE','KHOO','KHOR','KHU','KIA','KIM','KING','KO','KOAY','KOH','KOK','KONG','KOW','KWOK','KWONG','KU','KUA','KUAN','KUM',
        'LAH','LAI','LAM','LAU','LAW','LEAU','LEE','LENG','LEONG','LEOW','LEUNG','LEW','LI','LIAN','LIANG','LIAO','LIEW','LIM','LING','LIONG','LIOW',
        'LO','LOH','LOI','LOK','LOKE','LOO','LOOI','LOW','LU','LUO','LUM','LYE',
        'MA','MAH','MAK','MENG','MOK',
        'NEO','NEOH','NEW','NG','NGA','NGAN','NGEH','NGEOW','NGO','NGU','NGUEI','NII',
        'ONG','OO','OOI','OON','OONG','OUYANG',
        'P\'NG','PANG','PHANG','PHOON','PHOR','PHUA','PHUAH','POH','POON',
        'QIAN','QU','QUAH','QUAK','QUAN','QUEK',
        'SAM','SAU','SEAH','SEE','SEETHO','SENG','SEOH','SEOW','SHEE','SHI','SHUM','SIA','SIAH','SIAO','SIAUW','SIAW','SIEW','SIM','SIN','SIO','SIONG','SIOW','SIU','SOH','SONG','SOO','SOON','SU','SUM',
        'T\'NG','TAI','TAM','TAN','TAY','TANG','TEA','TEE','TEH','TEK','TENG','TEO','TEOH','TERN','TEW','TEY','THANG','THEW','THONG','THOO','THUM','THUN','TING','TIONG','TOH','TONG','TSE','TUNG',
        'VONG',
        'WAH','WAIY','WAN','WEE','WEN','WONG','WOO','WOON','WU',
        'XIA','XIONG','XU',
        'YAM','YAO','YIAW','YING','YIP','YANG','YAP','YAU','YEE','YEN','YEO','YEOH','YEONG','YEOW','YEP','YEW','YONG','YOW','YOU','YU','YUAN','YUEN',
        'ZHONG','ZHANG','ZHENG','ZHU','ZU'
    )
    
    __NAME_MS_MY_CHINESE_FIRST_NAME = (
        'AH','AI','AIK','AN','ANN','ANG','AU','AUN','AW',
        'BAE','BAI','BAK','BAN','BANG','BAO','BAU','BEE','BEH','BEI','BEN','BENG','BI','BIK','BIN','BING','BO','BOK','BONG','BOO','BOON','BOW','BU','BUI','BUK','BUN','BUNG',
        'CAI','CAR','CAW','CEE','CEH','CEK','CEN','CER',
        'CHA','CHAH','CHAI','CHAK','CHAM','CHAN','CHANG','CHAO','CHAP','CHAR','CHAT','CHAU','CHAW',
        'CHEA','CHEAH','CHEAM','CHEAN','CHEANG','CHEE','CHEEN','CHEK','CHEN','CHENG','CHEOK','CHEONG','CHER','CHET','CHEW',
        'CHI','CHIA','CHIH','CHIK','CHIN','CHING','CHIO','CHIT','CHIU',
        'CHO','CHOI','CHOK','CHON','CHONG','CHOO','CHOOI','CHOON','CHOONG','CHOR','CHOU','CHOW','CHOY',
        'CHU','CHUA','CHUAH','CHUAN','CHUA','CHUI','CHUK','CHUM','CHUN','CHUNG','CHUO','CHYE',
        'DA','DAI','DAN','DANG','DAO','DAU','DEE','DENG','DI','DIM','DIN','DING','DIONG','DO','DONG','DOO','DOU','DU','DUI','DUO',
        'EE','EH','EN','ENN','ER','ERN','EU','EW',
        'FA','FAH','FAI','FAM','FAN','FANG','FAT','FATT','FAY','FAYE','FEE','FEI','FEN','FENG','FERN','FEY','FOK','FON','FONG','FOO','FOON','FOONG','FU','FUI','FUK','FUN','FUNG',
        'GAI','GAK','GAM','GAN','GAO','GAU','GEE','GEK','GENG','GI','GIAP','GIN','GIT','GO','GOH','GOK','GON','GONG','GOO','GOON','GU','GUI','GUK','GUN','GUNG','GUNN',
        'HA','HAA','HAH','HAI','HAN','HANG','HAO','HAR','HAW','HE','HEE','HEI','HEN','HENG','HEONG','HER','HEW','HI','HII','HIN','HING','HIONG','HIU',
        'HO','HOE','HOI','HOK','HOM','HON','HONG','HOO','HOOI','HOOK','HOON','HOONG','HOR','HOU','HOW','HOY','HU','HUA','HUAN','HUANG','HUE','HUI','HUN','HUNG','HUO','HUP',
        'JAN','JANG','JAO','JEE','JEI','JEN','JENG','JEONG','JER','JET','JETT','JEU','JI','JIA','JIAN','JIANG','JIE','JIEN','JIET','JIM','JIN','JING','JIO','JIONG','JIT','JIU',
        'JO','JOE','JONG','JOO','JOON','JOONG','JOY','JU','JUN','JUNG','JYE',
        'KA','KAA','KAH','KAI','KAK','KAM','KAN','KANG','KAO','KAP','KAR','KAT','KAU','KAW','KAY','KE','KEAN','KEANG','KEAT','KEE','KEI','KEK','KEN','KENG','KER','KEU','KUEN','KEW','KEY',
        'KHA','KHAI','KHAN','KHANG','KHAR','KHAW','KHAY','KHEAN','KHEANG','KHEE','KHI','KHIA','KHIAN','KHIANG','KHO','KHOH','KHOI','KHOO','KHOR','KHU','KHUM','KHUNG',
        'KI','KIA','KIAN','KIANG','KIAP','KIAT','KIEN','KIET','KIM','KIN','KING','KIT','KO','KOE','KOH','KOI','KOK','KONG','KOO','KOONG','KOOR','KOR','KOU','KOW','KOY',
        'KU','KUA','KUANG','KUI','KUM','KUN','KUNG','KUO','KUONG','KUU',
        'LA','LAI','LAK','LAM','LAN','LANG','LAO','LAP','LAR','LAT','LAU','LAW','LAY',
        'LE','LEA','LEAN','LEANG','LEAT','LEE','LEEN','LEET','LEI','LEIN','LEIK','LEIU','LEK','LEN','LENG','LEON','LEONG','LEOW','LER','LEU','LEUNG','LEW','LEX','LEY',
        'LI','LIAH','LIAN','LIANG','LIAO','LIAT','LIAU','LIAW','LIE','LIEK','LIEM','LIEN','LIET','LIEU','LIEW','LIH','LIK','LIM','LIN','LING','LIO','LION','LIONG','LIOW','LIP','LIT','LIU',
        'LO','LOH','LOI','LOK','LONG','LOO','LOOI','LOOK','LOON','LOONG','LOR','LOU','LOW','LOY',
        'LU','LUA','LUI','LUK','LUM','LUN','LUNG','LUO','LUP','LUU',
        'MA','MAE','MAG','MAH','MAI','MAK','MAN','MANG','MAO','MAR','MAT','MAU','MAW','MAY','ME','MEA','MEE','MEG','MEH','MEI','MEK','MEL','MEN','MEU','MEW',
        'MI','MIE','MIIN','MIING','MIN','MING','MIU','MO','MOH','MOI','MOK','MON','MONG','MOO','MOON','MOONG','MOU','MOW','MOY','MU','MUA','MUI','MUM','MUN','MUU',
        'NA','NAA','NAH','NAI','NAM','NAN','NAO','NAU','NEE','NEI','NENG','NEO','NEU','NEW','NGA','NGAH','NGAI','NGAN','NGAO','NGAU','NGAW','NGO','NGU','NI','NIAN','NIANG','NIAO','NIAU','NIEN','NIK','NIN','NIU','NONG','NYET',
        'OH','OI','ONG','ONN','OO','OOI',
        'PAH','PAI','PAK','PAM','PAN','PANG','PAO','PAT','PAU','PAW','PAY','PEH','PEI','PEIK','PEK','PEN','PENG','PEY',
        'PHANG','PHENG','PHONG','PIK','PIN','PING','PO','POH','POK','POM','PONG','POOI','POU','POW','PU','PUA','PUAH','PUI','PUN',
        'QI','QIN','QING','QIU','QU','QUAN','QUAY','QUEN','QUI','QUEK','QUOK',
        'REI','REN','RIN','RING','RINN','RON','RONG','ROU','RU','RUI','RUO',
        'SAI','SAM','SAN','SANG','SAY','SHA','SHAK','SHAM','SHAN','SHANG','SHAO','SHAR','SHAU','SHAW','SHAY','SHE','SHEA','SHEE','SHEI','SHEK','SHEN','SHER','SHEW','SHEY','SHI','SHIA','SHIAN','SHIANG','SHIAO','SHIE','SHIH','SHIK','SHIM','SHIN','SHING','SHIO','SHIU',
        'SHO','SHOK','SHONG','SHOO','SHOU','SHOW','SHU','SHUI','SHUK','SHUM','SHUN','SHUNG','SHUO','SI','SIA','SIAH','SIAK','SIAM','SIAN','SIANG','SIAO','SIAU','SIAW','SIEN','SIEU','SIEW','SIH','SIK','SIM','SIN','SING','SIO','SIONG','SIOU','SIOW','SIT','SIU',
        'SO','SOH','SOI','SOK','SON','SONG','SOO','SOON','SOONG','SOU','SOW','SU','SUAN','SUANG','SUE','SUEN','SUI','SUK','SUM','SUN','SUNG','SUO',
        'TA','TAI','TAK','TAM','TAN','TANG','TAO','TAR','TAT','TATT','TAU','TAY','TEA','TEAK','TEAN','TEE','TEH','TEI','TEK','TEN','TENG','TEO','TEOH','TER','TET','TEU','TEW','TEY',
        'THA','THAI','THAM','THANG','THAU','THAY','THEE','THEO','THER','THEW','THEY','THIA','THIAN','THIEN','THO','THOK','THONG','THOO','THOR','THOU','THU','THUK','THUM','THUNG','THUR','TI','TIA','TIAH','TIAK','TIAM','TIAN','TIANG','TIEK','TIEN','TIK','TIM','TIN','TING','TIO','TIONG','TIU',
        'TO','TOH','TOK','TONG','TOO','TOR','TOU','TOW','TU','TUK','TUNG',
        'UNG',
        'VIN','VON','VOON',
        'WA','WAH','WAI','WAN','WANG','WAY','WEE','WEI','WEN','WENG','WEY','WHAY','WHEY','WI','WIN','WING','WO','WOH','WOI','WOK','WON','WONG','WOO','WOON','WU','WUI',
        'XI','XIA','XIAH','XIAN','XIANG','XIAO','XIAU','XIE','XIN','XING','XIONG','XIU','XU','XUN',
        'YAM','YAN','YANG','YAO','YAT','YATT','YAU','YAW','YE','YEE','YEN','YENG','YEO','YEOH','YEONG','YEP','YET','YEU','YEW','YI','YIH','YII','YIK','YIN','YING','YIP','YIT','YO','YOK','YON','YONG','YOO','YOU','YOW','YU','YUAN','YUE','YUEN','YUET','YUK','YUN','YUNG','YUP','YUT','YUTT',
        'ZA','ZAI','ZANG','ZAO','ZAU','ZEA','ZEAH','ZED','ZEE','ZEN','ZENG','ZEO','ZET',
        'ZHA','ZHAI','ZHAN','ZHANG','ZHAO','ZHAU','ZHEE','ZHEN','ZHENG','ZHET','ZHI','ZHONG','ZHU','ZHUNG',
        'ZI','ZIA','ZIAH','ZIAK','ZIAN','ZIANG','ZIAO','ZIAU','ZIT','ZO','ZOE','ZOU','ZU','ZUI','ZUK','ZUNG',
    )
    
    __en_jp_pinyin_dict = None
    
    __word_count_remove_engname = 3
        
    def __init__(self):
        
        data_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
        file_name_dict = os.path.join(data_path, self.__FILE_NAME_DICT)
        cus_file_name_dict = os.path.join(data_path, self.__FILE_NAME_EN_US_CUST_DICT)
        self.df_hkgov_pinyin = pd.read_excel(file_name_dict, sheet_name=self.__FILE_NAME_DICT_SHEET_HKGOV_PINYIN)
        self.dict_en = enchant.DictWithPWL("en_US", cus_file_name_dict)
        
        with open( os.path.join(data_path, self.__FILE_NAME_EN_JP_PINYIN_DICT), 'r', encoding='utf-8') as f:
            lines = []
            while (line := f.readline().strip()):
                lines.append(line)
                
            f.close()
            self.__en_jp_pinyin_dict = tuple(set(lines))  
            
            # reset value and clear memory
            lines = []
            del lines              
        
    def __filter_empty_dict(self, dict):
        dict_temp = {}
        for key, value in dict.items():
            if len(value) > 0:
                dict_temp[key] = value
                
        return dict_temp                
                                
    def check_name_in_jp_pinyin(self, ename):
        ename_words = ename.split(' ')
        words_pinyin = []
        words_not_pinyin = []        
        words_are_english = []
        
        for word in ename_words:
            if word in self.__en_jp_pinyin_dict:
                words_pinyin.append(word)
            else:
                words_not_pinyin.append(word)
                if self.dict_en.check(word):
                    words_are_english.append(word)
       
        res_d = {}
        res_d['jp_pinyin'] = 'Y' if (len(ename_words) == len(words_pinyin)) else 'N'
        res_d['jp_pinyin_n_eng'] = 'Y' if (len(ename_words) == len(words_pinyin)+len(words_are_english)) else 'N'
        
        temp_detail = { "jp_words_not_pinyin": words_not_pinyin, "jp_words_pinyin": words_pinyin, "jp_words_english": words_are_english}
        res_d['jp_pinyin_detail'] = self.__filter_empty_dict(temp_detail)
        
        return res_d         
        
    def check_name_in_hk_pinyin(self, ename):
        ename_words = ename.split(' ')
        words_hk_pinyin = []
        words_not_hk_pinyin = []        
        words_are_english = []
        words_like_eng_to_remove = []
        has_eng_word = False
        for word in ename_words:
            if word in self.df_hkgov_pinyin['e_word'].values:
                words_hk_pinyin.append(word)

            else:
                words_not_hk_pinyin.append(word)
                if self.dict_en.check(word):
                    words_are_english.append(word)
                    has_eng_word = True
                else:
                    words_like_eng_to_remove.append(word)
   
        words_length = len(ename_words)
        
        
        res_d = {}
        
        res_d['hk_pinyin'] = 'Y' if (words_length == len(words_hk_pinyin)) else 'N'
        res_d['hk_pinyin_n_eng'] = 'Y' if (len(words_hk_pinyin) and (len(words_like_eng_to_remove) == 1 or has_eng_word == True) and words_length == len(words_hk_pinyin)+len(words_are_english)+len(words_like_eng_to_remove)) else 'N'
        
        temp_detail= { "hk_words_not_pinyin": words_not_hk_pinyin, "hk_words_pinyin": words_hk_pinyin, "hk_words_english": words_are_english}
        # res_d['words_not_hk_pinyin'] = words_not_hk_pinyin
        # res_d['words_hk_pinyin'] = words_hk_pinyin
        # res_d['words_are_english'] = words_are_english
        res_d['hk_pinyin_detail'] = self.__filter_empty_dict(temp_detail)
        return res_d       
    
    def check_name_in_m_pinyin(self, ename):
        
        ewords = ename.split(' ')
        m_words_pinyin = []
        m_words_not_pinyin = []
        words_are_english = []

        for word in ewords:
            name_words = re.findall(zhon.pinyin.syllable, word, re.I) 

            # the word in name after pinyin syllable are the same on before and after filter
            if ''.join(name_words) != word.replace(' ',''):
                m_words_not_pinyin.append(word)
                if self.dict_en.check(word):
                    words_are_english.append(word)
            else:        
                words_temp = []
                for idx, word in enumerate(name_words, 1):
                    words_temp_is_m_pinyin = False
                    if word in ('A', 'O', 'E', 'I'):
                        words_temp.append(word)
                        whole_word = ''.join(words_temp)
                        m_words_not_pinyin.append(''.join(whole_word))                                                
                        words_temp = []        
                    elif '{} '.format(word) in ename and len(words_temp) <= 1:
                        words_temp_is_m_pinyin = True
                    elif len(words_temp) >= 2:
                        words_temp.append(word)
                        whole_word = ''.join(words_temp)
                        m_words_not_pinyin.append(''.join(whole_word))
                        if self.dict_en.check(whole_word):
                            words_are_english.append(whole_word)
                        words_temp = []        
                    elif idx == len(name_words):
                        words_temp_is_m_pinyin = True        
                    else:        
                        words_temp.append(word)
                        
                    if words_temp_is_m_pinyin:
                        words_temp.append(word)
                        if len(word) == 1:
                            m_words_pinyin.append(''.join(words_temp))            
                        else:                            
                            m_words_pinyin.append(' '.join(words_temp))            
                        words_temp = []                                

        res_d = {}
        res_d['m_pinyin'] = 'Y' if (len(ewords) == len(m_words_pinyin)) else 'N'
        res_d['m_pinyin_n_eng'] = 'Y' if (len(ewords) == len(m_words_pinyin)+len(words_are_english)) else 'N'
        temp_detail = {"m_words_not_pinyin": m_words_not_pinyin, "m_words_pinyin": m_words_pinyin, "m_words_english": words_are_english}
        
        res_d['m_pinyin_detail'] = self.__filter_empty_dict(temp_detail)
                
        return res_d

    def check_name_in_my_pinyin(self, ename):
        ewords = ename.split(' ')
        words_pinyin = []
        words_not_pinyin = []
        words_are_english = []
        words_in_first_name = []
        words_in_last_name = []

        for idx, word in enumerate(ewords, 1):
            if idx == 1:
                if word in self.__NAME_MS_MY_CHINESE_LAST_NAME:
                    words_pinyin.append(word)
                    words_in_last_name.append(word)                                       
                elif word in self.__NAME_MS_MY_CHINESE_FIRST_NAME:   
                    words_pinyin.append(word)
                    words_in_first_name.append(word)
                else:
                    words_not_pinyin.append(word)
                    if self.dict_en.check(word):
                        words_are_english.append(word)                                  
            # for position 2nd, 3rd and etc                     
            elif word in self.__NAME_MS_MY_CHINESE_FIRST_NAME:   
                words_pinyin.append(word)
                words_in_first_name.append(word)             
            elif word in self.__NAME_MS_MY_CHINESE_LAST_NAME:
                words_pinyin.append(word)
                words_in_last_name.append(word)                                                                   
            else:
                words_not_pinyin.append(word)
                if self.dict_en.check(word):
                    words_are_english.append(word)

        res_d = {}
        res_d['my_pinyin'] = 'Y' if (len(ewords) == len(words_pinyin)) else 'N'
        res_d['my_pinyin_n_eng'] = 'Y' if (len(ewords) == len(words_pinyin)+len(words_are_english)) else 'N'
        

            
        # res_d['my_pinyin_detail'] = { 
        temp_detail = {                                      
            "my_words_not_pinyin": words_not_pinyin, "my_words_pinyin": words_pinyin, 
            "my_words_first_name": words_in_first_name, "my_words_last_name": words_in_last_name,
            "my_words_english": words_are_english
        }
        
        # __filter_empty_dict
        
        # res_d_tmp_1 = {}
        # for key, value in res_d_tmp.items():
        #     if len(value) > 0:
        #         res_d_tmp_1[key] = value
        
        res_d['my_pinyin_detail'] = self.__filter_empty_dict(temp_detail)
        return res_d
                  
    def check_name_in_pinyin(self, ename, field_name):
        res_d = {}
        
        if is_none_or_empty_string(ename):
            return res_d
            
        ename_words = ename.split(' ')

        d_hk = self.check_name_in_hk_pinyin(ename)
        d_m = self.check_name_in_m_pinyin(ename)
        d_my = self.check_name_in_my_pinyin(ename)
        d_jp = None
        all_in_pinyin = False
        name_pinyin = None
        
        if (d_hk['hk_pinyin_n_eng'] == 'N' or d_hk['hk_pinyin'] == 'N') and (d_m['m_pinyin_n_eng'] == 'N') and (d_my['my_pinyin_n_eng'] == 'N'):
            
            d_jp = self.check_name_in_jp_pinyin(ename)
        
        # res_d[f'{field_name}_all_hk_pinyin'] = d_hk['all_hk_pinyin'] 
        # res_d[f'{field_name}_all_hk_pinyin_n_eng'] = d_hk['all_hk_pinyin_n_eng'] 
        # res_d[f'{field_name}_all_m_pinyin'] = d_m['all_m_pinyin'] 
        # res_d[f'{field_name}_all_m_pinyin_n_eng'] = d_m['all_m_pinyin_n_eng'] 
        # res_d[f'{field_name}_all_my_pinyin'] = d_my['all_my_pinyin'] 
        # res_d[f'{field_name}_all_my_pinyin_n_eng'] = d_my['all_my_pinyin_n_eng'] 
        
        # pinyin_detail_set = d_hk['hk_pinyin_detail'] | d_m['m_pinyin_detail'] | d_my['my_pinyin_detail']
        pinyin_detail_set = d_hk | d_m | d_my
        
        if (d_hk['hk_pinyin'] == 'Y') or (d_m['m_pinyin'] == 'Y') or (d_my['my_pinyin'] == 'Y'):
            all_in_pinyin = True

        if d_jp is not None:
            # res_d[f'{field_name}_all_jp_pinyin'] = d_jp['all_jp_pinyin'] 
            # res_d[f'{field_name}_all_jp_pinyin_n_eng'] = d_jp['all_jp_pinyin_n_eng'] 
            # pinyin_detail_set = pinyin_detail_set | d_jp['jp_pinyin_detail']
            pinyin_detail_set = pinyin_detail_set | d_jp
            
            all_in_pinyin = (all_in_pinyin or (d_jp['jp_pinyin'] == 'Y'))

        res_d[f'{field_name}_in_pinyin'] = 'Y' if all_in_pinyin else 'N'
        res_d[f'{field_name}_pinyin_detail'] = json.dumps(pinyin_detail_set)
        
        
        if (d_hk['hk_pinyin'] == 'Y' or d_m['m_pinyin'] == 'Y' or d_my['my_pinyin'] == 'Y' or (d_jp is not None)):
            res_d[f'{field_name}_pinyin'] = None            
        elif (d_hk['hk_pinyin'] == 'N') and (d_hk['hk_pinyin_n_eng'] == 'Y') and (len(d_hk['hk_pinyin_detail'].get('hk_words_english', [])) == 1) and (len(d_hk['hk_pinyin_detail'].get('hk_words_not_pinyin', [])) == 1) and (len(d_hk['hk_pinyin_detail'].get('hk_words_pinyin', [])) >= self.__word_count_remove_engname):
            if (len(d_hk['hk_pinyin_detail']['hk_words_english'][0]) > 1):
                res_d[f'{field_name}_pinyin'] = ' '.join(d_hk['hk_pinyin_detail']['hk_words_pinyin'])
                # print('testing hk name=' +  res_d[f'{field_name}_pinyin'])
        elif (d_m['m_pinyin'] == 'N') and (d_m['m_pinyin_n_eng'] == 'Y') and (len(d_m['m_pinyin_detail'].get('m_words_english', [])) == 1) and (len(d_m['m_pinyin_detail'].get('m_words_not_pinyin', [])) == 1) and (len(d_m['m_pinyin_detail'].get('m_words_pinyin', [])) >= self.__word_count_remove_engname):
            # print(d_m['m_pinyin_detail']['m_words_english'][0])
            if (len(d_m['m_pinyin_detail']['m_words_english'][0]) > 1):                
                res_d[f'{field_name}_pinyin'] = ' '.join(d_m['m_pinyin_detail']['m_words_pinyin'])
                # print('testing m name=' +  res_d[f'{field_name}_pinyin'])                    
        elif (d_my['my_pinyin'] == 'N') and (d_my['my_pinyin_n_eng'] == 'Y'):
            if (len(d_my['my_pinyin_detail'].get('my_words_english', [])) == 1) and (len(d_my['my_pinyin_detail'].get('my_words_not_pinyin', [])) == 1) and (len(d_my['my_pinyin_detail'].get('my_words_pinyin', [])) >= self.__word_count_remove_engname):
                if (len(d_my['my_pinyin_detail']['my_words_english'][0]) > 1):                
                    res_d[f'{field_name}_pinyin'] = ' '.join(d_my['my_pinyin_detail']['my_words_pinyin'])
        else:            
            res_d[f'{field_name}_pinyin'] = None

        # Y if with english in name 
        # else fallback original field in pinyin
        if res_d.get(f'{field_name}_pinyin', None) is not None:
            res_d[f'{field_name}_wo_eng_in_pinyin'] = 'Y' 
        elif res_d.get(f'{field_name}_in_pinyin', None) is not None:
            res_d[f'{field_name}_wo_eng_in_pinyin'] = res_d[f'{field_name}_in_pinyin']
        return res_d

    def check_address_pinyin(self, address):
        words = address.split(' ')
        
        words_hk_pinyin = []
        words_english = []        
        words_with_num = []        
        words_english_suggest = {}        
        for word in words:
            if word in self.df_hkgov_pinyin['e_word'].values:
                words_hk_pinyin.append(word)
            elif self.dict_en.check(word):
                words_english.append(word)
            elif re.match('[0-9]', word) is not None:
                words_with_num.append(word)
            else:                
                words_suggest = self.dict_en.suggest(word)
                words_english_suggest[word] = words_suggest
        
        res = {}
        res['hk_pinyin'] = words_hk_pinyin
        res['english'] = words_english
        res['with_num'] = words_hk_pinyin
        res['english_suggest'] = words_english_suggest
        return res
                       
    def check_nationality(self, name_eng, name_chi=None):
        country_code = None
        name_is_company = False
        for word in self.__NAME_COMPANY:
            if name_eng is not None:
                name_is_company = word in name_eng 
            if name_chi is not None and (not name_is_company):                
                name_is_company = word in name_chi
                
            if name_is_company:
                country_code = COUNTRY_CODE_COMPANY
                return country_code
        
        pinyin_res_dtl = self.check_name_in_pinyin(name_eng, 'name')            
        pinyin_res = json.loads(pinyin_res_dtl['name_pinyin_detail'])
        
        if pinyin_res['hk_pinyin_n_eng'] == 'Y':
            return COUNTRY_CODE_HK
        elif pinyin_res['m_pinyin_n_eng'] == 'Y':
            return COUNTRY_CODE_CN
        elif pinyin_res['my_pinyin_n_eng'] == 'Y':
            return COUNTRY_CODE_HK
        elif len(pinyin_res.get('jp_pinyin_n_eng', [])) == 1:
            if pinyin_res['jp_pinyin_n_eng'] == 'Y':
                return COUNTRY_CODE_JP
            else:
                return COUNTRY_CODE_NA
        else:
            return COUNTRY_CODE_NA            
            
                            
    def destroy(self):
        del [self.df_hkgov_pinyin, self.__en_jp_pinyin_dict]
        
    def __del_(self):
        self.destroy()
