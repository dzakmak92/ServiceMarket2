from services.numbers_de import de_num


def test_de_num():
    assert de_num(2) == "2"
    assert de_num(10) == "10"
    assert de_num(3.5) == "3,5"
    assert de_num("0.375") == "0,375"
    assert de_num(1200.0) == "1.200"
    assert de_num(47.35, 2) == "47,35"
    assert de_num(1047.3, 2) == "1.047,30"
