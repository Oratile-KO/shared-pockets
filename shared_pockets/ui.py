def print_separator(count):
    print("-" * count)

def retry_until_valid(validation_function, *args):
    while True:
        try:
            result = validation_function(*args)
            break

        except ValueError as e:
            print(e) 

    return result

def format_menu_options(valid_options): 
    if len(valid_options) == 1:
        return str(valid_options[0])

    return f"{', '.join(map(str, valid_options[:-1]))} or {valid_options[-1]}"

def build_invalid_input_message(valid_options):
    formatted_options = format_menu_options(valid_options)

    return f"Invalid input, please enter {formatted_options}!"

def validate_menu_selection(get_menu_input, valid_options):
    try:
        selected_choice = int(get_menu_input())

    except ValueError:  
        raise ValueError(build_invalid_input_message(valid_options))

    if selected_choice not in valid_options:
        raise ValueError(build_invalid_input_message(valid_options))
    
    return selected_choice