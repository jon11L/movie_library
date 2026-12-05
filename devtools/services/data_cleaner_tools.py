'''
devtools/services/data_cleaner_tools.py

This file will serve to store generic cleaning function  such as:
- stripping extra-spaces
- limitation char on given string
'''

def clean_str(text: str) -> str:
    """
    Clean a string <br>
    '  Tom   Hanks ' -> 'Tom Hanks'. Non-strings -> ''.
    """
    text = text.strip()
    return " ".join(text.split()) if isinstance(text, str) else ""

def check_character(character: str) -> str:
    """ 
    Ensure that character's name doesn't have more than 255 characters
    """
    character = str(character)
    if len((character)) >= 255:
        character = character[0:254]
    return character

def to_int(value) -> int | None:
    """
    value passed should be int. <br>
    Return None for anything unusable (incl. bool).
    """
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        print(f"Value passed is not type Int,  type: {type(value)}")
        return None
    return number