pattern_list_locate_name_eng = [
    ['CAN-ASP'],
    ['ASP', r'S[0-9]+', r'[0-9]+'], 
    ['ASPW', r'S[0-9]+', r'[0-9]+'], 
    ['ASP', r'S[0-9]+', r'\$[0-9,]+'],  
    ['ASP', r'\$[0-9,]+'],
    ['ASP', r'\$[0-9]+', r'[0-9]+'],  
    ['ASP', r'S[0-9]+'],  
    ['ASP'],  
    ['P-ASP'],
    ['REASP'],
    ['ASP', r'#[0-9]+'],
    ['ASP', r'[0-9]+'],
    ['ASP', r'[0-9]+', r'[0-9]+'],  
    ['ASP', r'[0-9]+', r'S[0-9]+'],  
    ['ASP', r'S[0-9]+', r'S[0-9]+'],  
    ['P-ASP', r'S[0-9]+', r'S[0-9]+'], 
    ['P-ASP', r'S[0-9]+', r'[0-9]+'],  
    ['P-ASP', r'S[0-9]+', r'\$[0-9]+'],
    ['P-ASP', r'\$[0-9,]+'],
    ['P-ASP', r'[0-9]+'],
    [r'ASP@[0-9]',r'S[0-9]+',r'[0-9]+'],
    [r'ASP [A-Z]', r'\$[0-9,]+'],
    ['ASSGT', r'\$[0-9,]+'],
    ['ASSGT', r'[0-9]+', r'[0-9]+'],
    ['ASSGT', r'\$[0-9]+', r'\$[0-9]+'],
    ['ASSGT', r'\$[0-9][A-Za-z][0-9]+', r'\$[0-9]+'],
    ['ASSGT', r'[0-9]+'],
    ['RE-ASP', r'\$[0-9]+']
]

pattern_list_locate_name_chi = [
    ['買賣合約', r'\$[0-9]+']
]
pattern_list_remove_useless_word = [
    r'[A-Z][0-9]',  
    r'BEDROOM',     
    r'UNIT',        
    r'https',
    r'ft[0-9]',
    r'[A-Z]:[0-9]',
    r'[0-9][A-Z]',
    r'^/[0-9]',
    r'^[0-9]$'
    r'#[A-Z]+$',
    r'#[0-9]+$',
    r'[0-9]+-[0-9]+'
]

pattern_list_remove_useless_word_final = [
    r'^[0-9]+$',  
    r'\$[0-9,]+'
]

pattern_14_digits = r'\b\d{14}\b'

patterns_to_remove = [
    r'[A-Z][0-9]', r'BEDROOM', r'UNIT', r'^BAL$', r'https',
    r'ft[0-9]', r'[A-Z]:[0-9]', r'[0-9][A-Z]', r'^/[0-9]',
    r'^[0-9]$', r': [0-9]+', r'[0-9]+/[0-9]+/[0-9]+',
    r'呎 價', r'土地', r'資料', r'物業', r'參考', r'Average',
    r'Registry', r'property', r'etc.', r'=', r'^[0-9]+$', r'^■$',
    r'^\) [0-9]+$', r'[0-9]+ [0-9]+'
]