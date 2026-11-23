from testflow.demo import brl, create_demo


def test_currency_uses_integer_cents():
    assert brl(123456) == "R$ 1.234,56"
    assert brl(9) == "R$ 0,09"


def test_checkout_requires_valid_input():
    with create_demo().test_client() as browser:
        assert browser.post("/adicionar/cafe", data={"quantidade": "0"}).status_code == 400
        assert browser.post("/adicionar/cafe", data={"quantidade": "2"}).status_code == 303
        invalid = browser.post("/finalizar", data={"nome": "J", "email": "incorreto"})
        assert invalid.status_code == 422
        assert "R$ 69,80" in invalid.get_data(as_text=True)
        order = browser.post("/finalizar", data={"nome": "Joana Demo", "email": "joana@example.test"},
                             follow_redirects=True)
        assert "R$ 69,80" in order.get_data(as_text=True)
        assert "Seu carrinho está vazio." in browser.get("/carrinho").get_data(as_text=True)
