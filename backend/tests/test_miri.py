from redact import is_valid_israeli_id

def test_valid_id():
    assert is_valid_israeli_id("000000018") == True
    
def test_invalid_id():
    assert is_valid_israeli_id("123456789") == False    