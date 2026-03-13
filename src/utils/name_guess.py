from tkinter import E
import pandas as pd
import re
import datetime
import opencc
import json
import os
import argparse
import pypinyin
import zhon.pinyin
from pypinyin import lazy_pinyin
from utils.name_pinyin import NamePinyin
from utils.data_cleansing import clean_w_space, dict_to_series
import numpy as np
import zhconv

cc = opencc.OpenCC('s2hk')

def load_json(x):
    ret = {}
    if x is None or (not isinstance(x, str)):
        return ret
    
    try:        
        ret = json.loads(x)
    except Exception as err:
        print(err)
    return ret        


def guess_name(df, b_or_s):
    result = []
    data = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='data') 
    special = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='Special_case')
    same = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='SAME')
    exception = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='Exception')
    company = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='Company')
    hk_ = pd.read_excel(r'src\utils\data\Surname_.xlsx', sheet_name='HK Spelling')
    
    if b_or_s == 'Buyer':
        rename_dict = {
            'buyer_eng_google': 'english name'
        }
    elif b_or_s == 'Seller':
        rename_dict = {
            "seller_eng_google": 'english name'
        }
    for old_name, new_name in rename_dict.items():
        if old_name in df.columns:
            df = df.rename(columns={old_name: new_name})
    
    df['chinese name'] = None
    df['english name'] = df['english name'].fillna('-')
    df['english name'] = df['english name'].astype(str)
    df['english name'] = df['english name'].apply(lambda x: zhconv.convert(x, 'zh-hans'))
    df['english name'] = df['english name'].apply(lambda x: pypinyin.pinyin(x, style=pypinyin.Style.NORMAL))
    df['english name'] = df['english name'].apply(lambda x: ' '.join([item for sublist in x for item in sublist]).upper())
    # Fill in the blanks
    ori_name_lst = df['english name']
    ori_name_lst = ori_name_lst.fillna(value = 'N/A')
    ori_name_c_lst = df['chinese name']
    ori_name_c_lst = ori_name_c_lst.fillna(value = 'N/A')
    execute_time = datetime.datetime.now()

    for i in range(len(df)):
        ori_name = ori_name_lst[i]
        eng_name = re.sub("[^A-Za-z\u4e00-\u9fa5]", " ", str(ori_name)) #Only keep English words
        if eng_name.replace(' ', '').isalpha() == False or ori_name == 'N/A': #Only numbers or punctuation marks?
            eng_name = 'N/A'        
        eng_name = eng_name.title() 
        
        ori_name_c = ori_name_c_lst[i]
        chin_name = re.sub("[^A-Za-z\u4e00-\u9fa5]", "", str(ori_name_c)) #Only keep Chinese words 
        if  chin_name.replace(' ', '').isalpha() == False or ori_name_c == 'N/A': #Only numbers or punctuation marks?
            chin_name = 'N/A'          
        chin_name = cc.convert(chin_name)

        ename = eng_name.split(' ')
        ename = [x.strip() for x in ename if x.strip() != ''] #delete ' '
        cname = [x.strip() for x in chin_name if x.strip() != ''] #delete ' '


        if '未能提供中文名稱' in chin_name:
            cname = 'N/A'

        if len(ename) == 1:
                e_surname = ename[0]
                e_givenname = []            
        else:
            e_surname = ename[0]
            e_givenname = ename[1:]

        c_surname = cname[0]
        c_givenname = cname[1:]
        
        name_c = pypinyin.pinyin(chin_name, heteronym=True, style=pypinyin.NORMAL)
        engname = ''.join(eng_name)

        if len(e_givenname) == 1:
            e_givenname.append(' ')

        value = re.findall(zhon.pinyin.syllable, eng_name, re.IGNORECASE)
        value_ = ''.join(value)
        eng_name_ = eng_name.replace(' ', '')

        value_giv = re.findall(zhon.pinyin.syllable, ' '.join(e_givenname[0:2]), re.IGNORECASE)
        value_giv_ = ''.join(value_giv)
        e_giv_ = ''.join(e_givenname[0:2]) 

        value_nonick = re.findall(zhon.pinyin.syllable, ' '.join(e_givenname[:-1]), re.IGNORECASE)
        value_nonick_ = ''.join(value_nonick)
        e_nonick_ = ''.join(e_givenname[:-1])
        
        value_nomidnick = re.findall(zhon.pinyin.syllable, ' '.join(e_givenname[2:]), re.IGNORECASE)
        value_nomidnick_ = ''.join( value_nomidnick)
        e_nomidnick_ = ''.join(e_givenname[2:])

        keyword = company['Keywords']
        lst = [i for i in keyword if i in eng_name or i in chin_name]

# 1) Find out the Non-compliant cases
        if 'N/A' in eng_name:
            Type = 'U'
            remark = 'Missing Value: English Name'
        
        elif len(e_givenname) == 0:
            Type = 'U'
            remark = 'Wrong input: English Name'

# 2)	Check Company Name special keywords => company
        elif len(lst) > 0:
            Type = 'C'
            remark = ''
        
# 3) 	Check Chinese Name translate = pinyin Name => mainland 
        else:
            remark = ''    
            pinyin = ''.join([ '(' + '|'.join([w for w in word]) + ')' if type(word) ==list else word  for word in name_c ]) #with nickname right after full name
            match = re.match(pinyin, engname, re.IGNORECASE)
            if match is not None:
                Type = 'M'
            else:
                pinyin_n = pinyin.replace(')(',')(.*)(', 1)  #with nickname right after surname
                match = re.match(pinyin_n, engname, re.IGNORECASE)
                if match is not None:
                    Type = 'M'

# 4)	Special key word (in special list) is Hong Kong => Hong Kong
                elif e_givenname[0] in exception['exceptional words'].values or e_givenname[1] in exception['exceptional words'].values:
                    remark = ''
                    Type = 'H'
                 
# 5)    Check English Name all pinyin (Speical Case)
                elif e_surname in data['SURNAME'].values:
                    if e_surname in special['name_eng'].values and c_surname in special['name_chin'].values:
                        if value_giv_ == e_giv_.strip():
                            if e_givenname[0] in hk_['HK Spelling'].values and e_givenname[1] in hk_['HK Spelling'].values:
                                Type = 'H'
                                remark = 'Name can be either Mandarin pinyin or Cantonese pinyin'
                            else:    
                                Type = 'M'
                                remark = ''

                        elif len(e_givenname) > 2:
                            if value_nonick_ == e_nonick_:        
                                if e_givenname[0] in hk_['HK Spelling'].values and e_givenname[1] in hk_['HK Spelling'].values:
                                    Type = 'H'
                                    remark = 'Name can be either Mandarin pinyin or Cantonese pinyin'
                                else:    
                                    Type = 'M'
                                    remark = ''                    
                        else:
                            Type = 'H'
                            remark = 'Surname is in "SAME" list and given name is not in Mandarin pinyin'

# 6)    Check Surname (without special case)
                    elif e_surname in same['name_eng'].values and c_surname in same['name_chin'].values:
                        e_index = same.index[same['name_eng'] == e_surname].tolist()
                        c_index = same.index[same['name_chin'] == c_surname].tolist()

                        for i in e_index:
                            for j in c_index:
                                if i == j:
                                    Type = same.at[i,'type']
                                    remark = ''

                    elif e_surname in same['name_eng'].values:
                        if value_giv_ == e_giv_.strip():
                            if e_givenname[0] in hk_['HK Spelling'].values and e_givenname[1] in hk_['HK Spelling'].values:
                                Type = 'H'
                                remark = 'Name can be either Mandarin pinyin or Cantonese pinyin'
                            else:    
                                Type = 'M'
                                remark = ''

                        elif len(e_givenname) > 2:
                            if value_nonick_ == e_nonick_:        
                                if e_givenname[0] in hk_['HK Spelling'].values and e_givenname[1] in hk_['HK Spelling'].values:
                                    Type = 'U'
                                    remark = 'Name with nickname can be either Mandarin pinyin or Cantonese pinyin'
                                else:    
                                    Type = 'M'
                                    remark = ''
                            else:
                                if e_givenname[1] in hk_['HK Spelling'].values and e_givenname[2] in hk_['HK Spelling'].values:       
                                    if  value_nomidnick_ == e_nomidnick_:
                                        Type = 'H'
                                        remark = 'Name can be either Mandarin pinyin or Cantonese pinyin'
                                    else:
                                        Type = 'H'
                                        remark = ''
                                elif  value_nomidnick_ == e_nomidnick_:
                                    Type = 'M'
                                    remark = ''
                                else:
                                    Type ='H'
                                    remark = 'Surname is in "SAME" list and Surname is in "SAME" list and given name is not in Mandarin pinyin'

                        else:
                            Type = 'H'
                            remark = 'Surname is in "SAME" list and Surname is in "SAME" list and given name is not in Mandarin pinyin'
                    
                    else:
                        index = data.index[data['SURNAME'] == e_surname].tolist()
                        Type = data.at[index[0],'TYPE']
                        remark = ''
                        

# 7)    Check Cantonese pinyin
                elif e_givenname[0] in hk_['HK Spelling'].values and e_givenname[1] in hk_['HK Spelling'].values:
                    remark = 'Name can be Cantonese pinyin'
                    Type = 'H'

# 8)	Check English Name all pinyin => mainland                                   
                else:
                    if value_ == eng_name_: 
                        Type = 'M'
                        remark = 'Full name is in Mandarin pinyin and surname is not in the database'

                    elif value_giv_ == e_giv_: 
                        Type = 'M'
                        remark = 'Only given name is in Mandarin pinyin and surname is not in the database'

                    else: 
                        Type = 'F'
                        remark = 'Surname is not in the database and name does not match with either Mandarin pinyin or Cantonese pinyin'
            
        d = (ori_name,ori_name_c,Type,remark,execute_time)
        result.append(d)

    df = pd.DataFrame(result, columns=['name_eng','name_chi','type','remark','execute_time'])
    return df     

def guess_name_2(data, b_or_s):
    df = data.copy()
    name_pinyin = NamePinyin()
    if b_or_s == 'Buyer':
        rename_dict = {
            'buyer_eng_google': 'english name'
        }
    elif b_or_s == 'Seller':
        rename_dict = {
            'seller_eng_google': 'english name'
        }

    for old_name, new_name in rename_dict.items():
        if old_name in df.columns:
            df = df.rename(columns={old_name: new_name})
    df['english name'] = df['english name'].apply(lambda x: zhconv.convert(x, 'zh-hans') if x else x)
    df['english name'] = df['english name'].apply(lambda x: pypinyin.pinyin(x, style=pypinyin.Style.NORMAL) if x else x)
    df['english name'] = df['english name'].apply(lambda x: ' '.join([item for sublist in x for item in sublist]).upper() if x else x)
    df.replace(np.nan, None, inplace=True)
    df[f'eng_name_clean']=df['english name'].apply(clean_w_space)
    df_pinyin = df['eng_name_clean'].apply(lambda x: name_pinyin.check_name_in_pinyin(x , 'guess'))
    df_pinyin = df_pinyin.apply(dict_to_series)
    df_pinyin['guess_pinyin_detail'] = df_pinyin['guess_pinyin_detail'].apply(lambda x: load_json(x))
    df_pinyin_detail = pd.json_normalize(df_pinyin['guess_pinyin_detail'])
    df_result = pd.concat([df, df_pinyin_detail], axis=1)
    if 'jp_pinyin' not in df_result.columns:
        df_result['jp_pinyin'] = 'N'
    if 'jp_pinyin_n_eng' not in df_result.columns:
        df_result['jp_pinyin_n_eng'] = 'N'
    
    return df_result   

def transform_data(input_df):
    df = input_df.copy()
    dictionary_df = pd.read_excel(r'src\utils\data\type_dictionary.xlsx',index_col=False)

    df['english name'] = df['english name'].astype(str)

    df['english name'] = df['english name'].str.strip()

    df['english name - Copy'] = df['english name']

    split_columns = df['english name - Copy'].str.split(expand=True)
    split_columns.columns = [f'english name.{i+1}' for i in range(split_columns.shape[1])]
    df = pd.concat([df, split_columns], axis=1)

    for col in split_columns.columns:
        df[col] = df[col].astype(str)

    unpivoted = df.melt(id_vars=['english name'], value_vars=split_columns.columns, 
                        var_name='Attribute', value_name='Value')

    merged = unpivoted.merge(dictionary_df[['Name', 'Type']], left_on='Value', right_on='Name', 
                            how='left', suffixes=('', '_dict'))

    filtered = merged[merged['Type'].notnull()]
    
    filtered = filtered.drop(columns=['Attribute'])

    grouped = filtered.groupby('english name', as_index=False).agg(Type_no=('Type', 'max'))

    grouped['type_ref'] = grouped['Type_no'].map({3: 'F', 2: 'M'}).fillna('H')

    result = grouped.drop(columns=['Type_no'])

    return result 

def type_ref_mapping(row, result_df):
    if row['jp_pinyin_n_eng'] == 'Y':
        return 'F'
    else:
        match = result_df[result_df['english name'] == row['eng_name_clean']]
        if not match.empty:
            return match['type_ref'].values[0]
        else:
            return row['type']

def type_final_mapping(row):
    if row['type'] == 'H' and row['name_type_ref'] == 'H' and (row['hk_pinyin_n_eng'] == 'Y' or row['hk_pinyin'] == 'Y'):
        return 'H'
    elif row['type'] == 'M' and row['name_type_ref'] == 'M' and (row['m_pinyin_n_eng'] == 'Y' or row['m_pinyin'] == 'Y'):
        return 'M'
    elif row['type'] == 'F' and row['name_type_ref'] == 'F' and (row['my_pinyin_n_eng'] == 'Y' or row['my_pinyin'] == 'Y'):
        return 'F'
    elif row['jp_pinyin_n_eng'] == 'Y' or row['jp_pinyin'] == 'Y':
        return 'F'
    elif row['type'] == 'F' and row['name_type_ref'] == 'F' and row['hk_pinyin_n_eng'] == 'N' and row['hk_pinyin'] == 'N' and row['m_pinyin_n_eng'] == 'N' and row['m_pinyin'] == 'N':
        return 'F'
    else:
        return 'U' 
    
def type_final_mapping_seller(row):
    if row['type'] == 'H' and row['name_type_ref_seller'] == 'H' and (row['hk_pinyin_n_eng'] == 'Y' or row['hk_pinyin'] == 'Y'):
        return 'H'
    elif row['type'] == 'M' and row['name_type_ref_seller'] == 'M' and (row['m_pinyin_n_eng'] == 'Y' or row['m_pinyin'] == 'Y'):
        return 'M'
    elif row['type'] == 'F' and row['name_type_ref_seller'] == 'F' and (row['my_pinyin_n_eng'] == 'Y' or row['my_pinyin'] == 'Y'):
        return 'F'
    elif row['jp_pinyin_n_eng'] == 'Y' or row['jp_pinyin'] == 'Y':
        return 'F'
    elif row['type'] == 'F' and row['name_type_ref_seller'] == 'F' and row['hk_pinyin_n_eng'] == 'N' and row['hk_pinyin'] == 'N' and row['m_pinyin_n_eng'] == 'N' and row['m_pinyin'] == 'N':
        return 'F'
    else:
        return 'U' 
    
def agg_mapping_result(data,b_or_s):
    df = data.copy()
    
    if b_or_s == 'Buyer':
        name_guess_result_1 = guess_name(df, 'Buyer')
        name_guess_result_2 = guess_name_2(df, 'Buyer')
        # temp_df = pd.concat([name_guess_result_1['type'], name_guess_result_2[['eng_name_clean','hk_pinyin_n_eng', 'm_pinyin_n_eng', 'jp_pinyin_n_eng']]], axis=1)
        temp_df = pd.concat([name_guess_result_1['type'], name_guess_result_2[['eng_name_clean','hk_pinyin_n_eng', 
                                                                                'm_pinyin_n_eng', 'jp_pinyin_n_eng',
                                                                                'hk_pinyin', 'm_pinyin',
                                                                                'my_pinyin_n_eng', 'my_pinyin',
                                                                                'jp_pinyin']]], axis=1)
        result_df = pd.DataFrame(columns=['english name', 'type_ref'])
        result_df['english name'] = df['buyer_eng_google']
        result_df = transform_data(result_df)
        if 'jp_pinyin_n_eng' not in temp_df.columns:
            temp_df['jp_pinyin_n_eng'] = ''
        temp_df['name_type_ref'] = temp_df.apply(lambda x: type_ref_mapping(x, result_df), axis=1)
        temp_df['name_type'] = temp_df.apply(lambda x: type_final_mapping(x), axis=1)
        df = pd.concat([df, temp_df[['name_type_ref','name_type']]], axis=1)
        chinese_pattern = re.compile(r'^[\u4e00-\u9fff]+$')
        df['buyer_eng_google'].fillna('', inplace=True)
        df['name_type'] = df.apply(lambda row: 'M' if bool(chinese_pattern.match(row['buyer_eng_google'])) else row['name_type'], axis=1)

    elif b_or_s == 'Seller':
        name_guess_result_1 = guess_name(df, 'Seller')
        name_guess_result_2 = guess_name_2(df, 'Seller')
        # temp_df = pd.concat([name_guess_result_1['type'], name_guess_result_2[['eng_name_clean','hk_pinyin_n_eng', 'm_pinyin_n_eng', 'jp_pinyin_n_eng']]], axis=1)
        temp_df = pd.concat([name_guess_result_1['type'], name_guess_result_2[['eng_name_clean','hk_pinyin_n_eng', 
                                                                                'm_pinyin_n_eng', 'jp_pinyin_n_eng',
                                                                                'hk_pinyin', 'm_pinyin',
                                                                                'my_pinyin_n_eng', 'my_pinyin',
                                                                                'jp_pinyin']]], axis=1)
        result_df = pd.DataFrame(columns=['english name', 'type_ref'])
        result_df['english name'] = df['seller_eng_google']
        result_df = transform_data(result_df)
        if 'jp_pinyin_n_eng' not in temp_df.columns:
            temp_df['jp_pinyin_n_eng'] = ''
        temp_df['name_type_ref_seller'] = temp_df.apply(lambda x: type_ref_mapping(x, result_df), axis=1)
        temp_df['name_type_seller'] = temp_df.apply(lambda x: type_final_mapping_seller(x), axis=1)
        df = pd.concat([df, temp_df[['name_type_ref_seller','name_type_seller']]], axis=1)
        chinese_pattern = re.compile(r'^[\u4e00-\u9fff]+$')
        df['seller_eng_google'].fillna('', inplace=True)
        df['name_type_seller'] = df.apply(lambda row: 'M' if bool(chinese_pattern.match(row['seller_eng_google'])) else row['name_type_seller'], axis=1)
    return df
        
# def engine():
#     app_path = os.getcwd()
#     with open( os.path.join( app_path, 'config', 'db_config.json') ) as f:
#         db_config = json.load(f)

#     data_factory = DataFactory(db_config['database']['target'], db_config['library'], True)

#     return data_factory

# def input_table(data_factory):
#     file_name = input('Please input the filepath:')

#     table_name = 'guess_name_input'

#     sql_create_surname = """
#     create table {table_name}
#     (
#     id  number(10) generated by default as identity ( start with 1 maxvalue 9999999999 minvalue 1 cycle cache 20 order keep noscale) not null,
#     name_eng           varchar2(50 byte),
#     name_chin          nvarchar2(50),

#     )    
#     """.format(table_name=table_name)

#     input = pd.read_excel(file_name)
#     input.to_sql(table_name, data_factory.engine, if_exists='replace', index=False)

#     data_factory.create_table_if_not_exist(table_name, sql_create_surname)


# def output_file(table_name_in, data_factory):
#     #input_table()
    
#     table_name = 'guess_name_output' 

#     sql_create_surname = """
#     create table {table_name}
#     (
#     id  number(10) generated by default as identity ( start with 1 maxvalue 9999999999 minvalue 1 cycle cache 20 order keep noscale) not null,
#     name_eng           varchar2(50 byte),
#     name_chi          nvarchar2(50),
#     type           varchar2(50 byte),
#     remark           varchar2(500 byte) null,
#     execute_time timestamp(6)
#     )    
#     """.format(table_name=table_name)

#     data_factory.create_table_if_not_exist(table_name, sql_create_surname)
    
#     a = str(table_name_in)

#     sql_cmd = 'select * from ' + a
#     input_data = pd.read_sql(sql=sql_cmd, con=data_factory.engine)
    
#     if set(input_data).issuperset(['name', 'name_chi']): 
#         result = test(input_data)
#         result.to_sql(table_name, data_factory.engine, if_exists='append', index=False)

#     else:
#         print('Columns must be "name" and "name_chi"')


# def if_sql():
#     table_name = input('Please enter the table name:')
#     data_factory = engine()
#     output_file(table_name, data_factory)
#     print('Done')


# def if_excel():
#     file_path = input('Please enter the file path:')
#     file_path = file_path.replace('"', '').strip()
#     df = pd.read_excel(file_path)

#     if set(df).issuperset(['name', 'name_chi']):
#         file_name = ('result_%s.xlsx' % datetime.datetime.today().strftime("%Y_%m_%d-%H_%M_%S") )
#         result = test(df)

#         result.to_excel(file_name)
#         print('Successfully download:',file_name)
#     else:
#         print('Columns must be "name" and "name_chi"')


# def parse_args():
#     parser = argparse.ArgumentParser(description='Process program input ')
#     parser.add_argument('--input',help='input excel or sql')

#     args = parser.parse_args()
#     return args.input


# def main(args_input):
#     if args_input == 'sql':
#         if_sql() 
#     elif args_input == 'excel':
#         if_excel()
#     else:
#         raise Exception('Invalid input. Please enter only [excel] or [sql]')


# if __name__ == '__main__':
#     args_input = parse_args()
#     main(args_input)
