import logging
import traceback
import sys
import os
import copy
import json
from .database_connector import DatabaseConnector
from .srpe_orm import *
from datetime import datetime, timedelta
from . import constants as pc
from .srpe_orm import *
from .scraped_prop_info_orm import *
from sqlalchemy.orm import sessionmaker
from sqlalchemy import sql, text
from utils import parse_value_for_compare

PATTERN_SRPE_FILE_ORG_PATTERN = r'\-(?P<file>[a-zA-Z0-9]+\.pdf)'
class DatawhConnector(DatabaseConnector):
    def _convert_fields_to_datetime(self, dict, fields):
        for field in fields:
            if dict[field] is not None and dict[field].strip() != '':
                dict[field] = datetime.strptime(dict[field], '%Y-%m-%d %H:%M:%S')
            else: 
                dict[field] = None   
        
    def create_srpe_batch_id(self, job_type, job_desc=None, job_params=None):
        func_name = sys._getframe().f_code.co_name

        srpe_batch_id = 0
        update_by = os.getlogin()
        srpe_batch = SrpeBatch(status='A', proc_id=os.getpid(),
                               job_type=job_type, job_desc=job_desc, 
                               job_params=job_params,
                               update_by=os.getlogin()) 
        session = self.Session()
        try:
            session.add(srpe_batch)
            session.commit()
            srpe_batch_id = srpe_batch.srpe_batch_id
        except Exception as err:
            err_msg = err
            err_traceback = traceback.format_exc()
            self.logger.error(f'{func_name}:Error: {err_msg}')
            self.logger.error(f'{func_name}:Traceback: {err_traceback}')
            session.rollback()
        finally:
            session.close()

        return srpe_batch_id  
            
    def update_srpe_batch_status(self, srpe_batch_id, steps=None, status=None, job_params=None, record_count=None, error_msg=None, key_fields=None):
        values = {}
        if steps is not None:
            values['steps'] = steps
        if status is not None:
            values['status'] = status
        if job_params is not None:
            values['job_params'] = job_params
        if record_count is not None:
            values['record_count'] = record_count            
        if error_msg is not None:
            values['error_msg'] = error_msg
            values['status'] = REC_STATUS_ERROR            
        if key_fields is not None:
            values['key_fields'] = key_fields
            
        self.update_srpe_batch_info(srpe_batch_id, values)            
                
    def update_srpe_batch_info(self, srpe_batch_id, values):
        # values suppose python dictionary for field to update
        func_name = sys._getframe().f_code.co_name

        session = self.Session()
        values['update_by'] = os.getlogin()
        try:
            session.query(SrpeBatch).filter(SrpeBatch.srpe_batch_id==srpe_batch_id).update(values)
            session.commit()
        except Exception as err:
            err_msg = err
            err_traceback = traceback.format_exc()
            self.logger.error(f'{func_name}:Error: {err_msg}')
            self.logger.error(f'{func_name}:Traceback: {err_traceback}')
            session.rollback()
        finally:
            session.close()   
        
    def create_and_update_objects(self, items, orm_class, primary_keys=None, force_insert=False):
        func_name = sys._getframe().f_code.co_name
        

        Session = sessionmaker(bind=self.engine)
        session = Session()
        update_items, affected_items, existing_item = [], [], False
        mapper = inspect(orm_class)
        primary_keys_inspected = [key.name for key in mapper.primary_key]
        
        # get primary key if primary_key is not given
        if primary_keys is None:
            primary_keys = primary_keys_inspected
            
        try:
            for item in items:
                # existing_item = session.query(orm_class).filter_by(**{primary_key: item[primary_key]}).first()
                filter_dict = {key: item[key] for key in primary_keys}
                if (not force_insert):
                    existing_item = session.query(orm_class).filter_by(**filter_dict).first()
                
                if (not force_insert) and (existing_item):
                    diff = False
                    for key, value in item.items():
                        before_value = getattr(existing_item, key) if getattr(existing_item, key) is not None else ''
                        before_value = parse_value_for_compare(before_value)
                        
                        after_value = value if value is not None else ''                        
                        after_value = parse_value_for_compare(after_value)
                        
                        if before_value != after_value:
                            diff = True
                            setattr(existing_item, key, value)
                    if diff:
                        setattr(existing_item, 'update_by', os.getlogin())
                        affected_items.append( {'item': existing_item, 'record_mode':'update'} )                        
                else:
                    new_item = orm_class(**item)
                    setattr(new_item, 'update_by', os.getlogin())
                    session.add(new_item)
                    affected_items.append( {'item': new_item, 'record_mode': 'insert'} )                        

            session.commit()
            
            update_items = []
            for a_item in affected_items:
                update_item = {}
                for key in primary_keys_inspected:
                    update_item[key] = getattr(a_item['item'], key)
                update_item['record_mode'] = a_item['record_mode']
                
                update_items.append(update_item)                                     
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            session.rollback()
        finally:
            session.close()
            
        return update_items      
                
    def query_to_dict(self, sql_stmt):
        stmt = sql.text(sql_stmt)
        with self.engine.connect() as connection:
            rs = connection.execute(stmt)
            rs_dict = rs.mappings().all()
            
        res_dict = []            
        for obj in rs_dict:
            res_dict.append(dict(obj))
        return res_dict        
                        
    def get_price_list_downloaded(self, dev_id):
        sql_stmt = f"""
select price_list_no, file_name, file_size, revision_date from {TABLE_SRPE_DEV_DOC}
where doc_type='{DOC_TYPE_PRICE_LIST}' and dev_id={dev_id} and file_name is not null        
order by price_list_no
        """    
        rs = self.query_to_dict(sql_stmt)
        result = []
        for r in rs:
            
            match = re.search(PATTERN_SRPE_FILE_ORG_PATTERN, r['file_name'], re.IGNORECASE)
            if match is not None:
                item = f"{r['price_list_no']}_{r['file_size']}_{r['revision_date'].strftime('%Y-%m-%d')}_{match['file']}".upper()
                result.append(item)
        return result   
                 
    def get_reg_of_tran_downloaded(self, dev_id):
        sql_stmt = f"""
select file_name, file_size, revision_date from {TABLE_SRPE_DEV_DOC}
where doc_type='{DOC_TYPE_TRANSACTIONS}' and dev_id={dev_id}
        """    
        rs = self.query_to_dict(sql_stmt)
        result = []
        for r in rs:
            
            match = re.search(PATTERN_SRPE_FILE_ORG_PATTERN, r['file_name'], re.IGNORECASE)
            if match is not None:
                item = f"{r['file_size']}_{r['revision_date'].strftime('%Y-%m-%d_%H-%M')}_{match['file']}".upper()
                result.append(item)
        return result   

    def get_sales_brochure_page_downloaded(self, dev_id, content):
        sql_stmt = f"""
select count(*) as rec_cnt from {VIEW_SRPE_DEV_DOC_DESC_V}
where dev_id={dev_id} and doc_type='{DOC_TYPE_SALES_BROCHURE}' and file_meta_data like '{content}'
        """    
        rs = self.query_to_dict(sql_stmt)
        result = (rs[0]['rec_cnt'] > 0)
        rs = None
        return result       
    
    def get_sales_brochure_files_downloaded(self, dev_id):
        sql_stmt = f"""
select file_name, file_size from {VIEW_SRPE_DEV_DOC_ATTACHMENT_DESC_V}
where dev_id={dev_id}
        """    
        rs = self.query_to_dict(sql_stmt)
        result = []
        for r in rs:
            
            match = re.search(PATTERN_SRPE_FILE_ORG_PATTERN, r['file_name'], re.IGNORECASE)
            if match is not None:
                item = f"{r['file_size']}_{match['file']}".upper()
                result.append(item)
        return result       
    
        
    def get_dev_parser_config(self, dev_id):
        with self.engine.connect() as connection:
            sql = f'select remark_parser_rt, remark_parser_pl, params_parser_rt, params_parser_pl from {TABLE_SRPE_DEV} where dev_id={dev_id}'
            rs = self.query_to_dict(sql)

        if len(rs) == 0:
            self.logger.error(f'no record by {sql}')        
        # return first record for parser configuration
        return rs[0]           
                
    def get_dev_phase_name_list(self):
        with self.engine.connect() as connection:
            stmt = """
            update srpe_dev t2
            set t2.dev_doc_revision_date = (
                select max(t1.revision_date)
                from srpe_dev_doc t1
                where t1.dev_id = t2.dev_id
            )
            where exists(
                select 1 
                from srpe_dev_doc t1
                where t1.dev_id = t2.dev_id
            )
            """
            stmt = text(stmt)
            rs = connection.execute(stmt)
            connection.commit()
            sql = """
select pid, pty_name, dev_id, dev_phase_name_en, dev_phase_name_tc, phase_no_en, sales_manager, dev_doc_revision_date from SRPE_DEV_DESC_V
order by dev_doc_revision_date desc nulls last           
            """
            rows = self.query_to_dict(sql)
            
        return rows            
    
    def create_sales_brochure(self, doc, attachments):
        
        func_name = sys._getframe().f_code.co_name
        doc_id = None
        try:
            Session = sessionmaker(bind=self.engine)
            session = Session()
        
            attachment_items = [ SrpeDevDocAttachment(**item) for item in attachments ]                
            create_item = SrpeDevDoc(**doc)        
            create_item.attachment_items = attachment_items
            session.add(create_item)      
            session.commit()
            doc_id = create_item.srpe_dev_doc_id
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            session.rollback()
        finally:
            session.close()
            session = None            

        update_item =  {'srpe_dev_doc_id': doc_id, 'record_mode': 'insert'}
        return update_item
                
    def get_sales_brochure_by_batch_id(self, batch_id):
        sql = f"""
SELECT t1.dev_id, t1.srpe_dev_doc_id as doc_id, to_char(t2.exam_date, 'YYYY-mm-dd') as exam_date , t1.sales_manager, t1.pid, listagg(t1.file_name,',') within group (order by t1.file_name)  as input_file
from {VIEW_SRPE_DEV_DOC_ATTACHMENT_DESC_V} t1 inner join {VIEW_SRPE_BATCH_DEV_DOC_DESC_V} t2 on t1.srpe_dev_doc_id=t2.srpe_dev_doc_id
where t2.srpe_batch_id={batch_id}
and t1.doc_type='{DOC_TYPE_SALES_BROCHURE}'
group by t1.dev_id, t1.srpe_dev_doc_id, t2.exam_date, t1.sales_manager, t1.pid         
        """
        rs = self.query_to_dict(sql)
        return rs
        
    def get_doc_ids_by_batch_id(self, srpe_batch_id):
        sql_stmt = f"""
select srpe_batch_id, doc_type, count(*) as rec_count, listagg( srpe_dev_doc_id, ',') as doc_ids from {VIEW_SRPE_BATCH_DEV_DOC_DESC_V}
where srpe_batch_id in ({srpe_batch_id})
group by srpe_batch_id, doc_type   
        """
        rs = self.query_to_dict(sql_stmt)
        return rs
                        
    def get_pid_by_dev_id(self, pid):
        sql_stmt = f"""
select dev_id from {VIEW_SRPE_DEV_DESC_V} where pid={pid}
        """
        rs = self.query_to_dict(sql_stmt)        
       
        return rs[0]['dev_id'] if rs is not None and len(rs) > 0 else None
    
    def get_historial_scraped_prop_info_cl(self, date_list):      
        self.logger.info("Start Get Historical Scraped Property Information (From Centaline)")
        date_list_str = ", ".join(f"TO_DATE('{date}', 'YYYY-MM-DD HH24:MI:SS')" for date in date_list)
        sql_stmt = f"""
                select info_date, address, floor_plan, price, changes, saleable_area, unit_rate, source from {TABLE_CENTALINE_TRAN_INFO}
                where INFO_DATE in ({date_list_str})
                """
        
        rs = self.query_to_dict(sql_stmt)
        self.logger.info("Complete Get Historical Scraped Property Information (From Centaline)")
        
        return rs
    
    def get_historial_scraped_prop_info_rc(self, date_list):      
        self.logger.info("Start Get Historical Scraped Property Information (From Ricacorp)")
        date_list_str = ", ".join(f"TO_DATE('{date}', 'YYYY-MM-DD HH24:MI:SS')" for date in date_list)
        sql_stmt = f"""
                select registration_date, last_hold, address, price, changes, saleable_area, gross_area, source from {TABLE_RICACORP_TRAN_INFO}
                where registration_date in ({date_list_str})
                """
        
        rs = self.query_to_dict(sql_stmt)
        self.logger.info("Complete Get Historical Scraped Property Information (From Ricacorp)")
        
        return rs
    
    def get_historial_scraped_prop_info_hkp(self, date_list):      
        self.logger.info("Start Get Historical Scraped Property Information (From Hong Kong Property)")
        date_list_str = ", ".join(f"TO_DATE('{date}', 'YYYY-MM-DD HH24:MI:SS')" for date in date_list)
        sql_stmt = f"""
                select registration_date, holding_period, address, layout, price, saleable_area, price_ft from {TABLE_HKP_TRAN_INFO}
                where registration_date in ({date_list_str})
                """
        
        rs = self.query_to_dict(sql_stmt)
        self.logger.info("Complete Get Historical Scraped Property Information (From Hong Kong Property)")
        
        return rs
    
    
    
    def upload_scraped_prop_info(self, result_items, centaline_prop_orm):
        func_name = sys._getframe().f_code.co_name
        Session = sessionmaker(bind=self.engine)
        session = Session()
        
        try:
            self.logger.info("Start Upload Scraped Property Information")
            for result_data in result_items:

                result_info = centaline_prop_orm(**result_data)
                session.add(result_info)
            session.commit()
            self.logger.info("Complete Upload Scraped Property Information")
        except Exception as err:
            self.logger.error(f'{func_name}: Error: {err}')
            self.logger.error(f'{func_name}: Traceback: {traceback.format_exc()}')
            session.rollback()
        finally:
            session.close()

    def upsert_eprc_data_bulk(self, result_items, eprc_data_orm):
        func_name = sys._getframe().f_code.co_name
        Session = sessionmaker(bind=self.engine)
        session = Session()

        results = {
            'total_records': len(result_items),
            'created': 0,
            'updated': 0,
            'errors': 0,
            'error_messages': [],
            'failed_memonos': [],
            'successful_memonos': []
        }

        for data in result_items:
            if not isinstance(data, dict):
                results['errors'] += 1
                results['error_messages'].append('Record is not a dictionary')
                continue
                
            if 'memono' not in data:
                results['errors'] += 1
                results['error_messages'].append('Dictionary missing memono key')
                continue

            try:
                # Try to find existing record
                existing_record = session.query(eprc_data_orm).get(data['memono'])
                
                if existing_record:
                    # Update existing record
                    for key, value in data.items():
                        if hasattr(existing_record, key) and key != 'memono':
                            setattr(existing_record, key, value)
                    results['updated'] += 1
                    action = 'updated'
                else:
                    # Create new record
                    new_record = eprc_data_orm(**data)
                    session.add(new_record)
                    results['created'] += 1
                    action = 'created'
                
                session.flush()  # Flush changes but don't commit yet
                results['successful_memonos'].append({
                    'memono': data['memono'],
                    'action': action
                })
                
            except Exception as e:
                session.rollback()
                results['errors'] += 1
                results['error_messages'].append(f"Database error for memono {data.get('memono')}: {str(e)}")
                results['failed_memonos'].append(data.get('memono'))

        try:
            session.commit()  # Commit all successful operations at once
        except Exception as e:
            session.rollback()
            results['errors'] += results['created'] + results['updated']
            results['created'] = 0
            results['updated'] = 0
            results['error_messages'].append(f"Batch commit failed: {str(e)}")
            results['failed_memonos'].extend([x['memono'] for x in results['successful_memonos']])
            results['successful_memonos'] = []
        finally:
            session.close()

        return results
                        
        