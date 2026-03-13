import os

def create_process_params(process, arg_values):
    
    result, args = [], []
    path = os.path.join(*process['path'])
    execute = os.path.join(*process['execute'])
    if 'args' in process:
        for arg in process['args']:
            if arg in arg_values:
                args.append(f'--{arg}')
                args.append(arg_values[arg])
    else:
        for key, value in arg_values.items():
            args.append(f'--{key}')
            # do not append value if value is none
            if value is not None:
                args.append(f'{value}')
            
    result.append(process['cmd'])
    result.append(execute)
    result.extend(args)

    return path, result
