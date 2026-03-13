GENERAL_CONNECT_STR = '{dialect}+{driver}://{userid}:{passwd}@{host}:{port}/{dbname}'
MSSQL_CONNECT_STR = '{dialect}+{driver}://{userid}:{passwd}@{host}:{port}/{dbname}'
ORACLE_CONNECT_STR = '{dialect}+{driver}://{userid}:{passwd}@{host}:{port}/{dbname}'
ORACLE_SERVICE_STR = 'Driver={driver};DBQ={host}:{port}/{service_name};Uid={userid};Pwd={passwd}'
SQLITE_CONNECT_STR = '{driver}:///{db_file}'

SQL_DRIVER_CX_ORACLE = 'cx_oracle'
SQL_DRIVER_MSSQL = 'pymssql'
SQL_DRIVER_MYSQL = 'pymysql'

SQL_DRIVER_SQLITE = 'sqlite'

MONITOR_STATUS_START = 'start'
MONITOR_STATUS_RUNNING = 'running'
MONITOR_STATUS_END = 'end'

MONITOR_STATUS_CSV_COL_TOTAL = 3
MONITOR_STATUS_COL_STATUS = 2

MONITOR_STATUS_FILE_EXIT_SUFFIX = 'exit'