import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as conditions
from selenium.webdriver.support.ui import WebDriverWait


def visible(driver, testid):
    return WebDriverWait(driver, 5).until(
        conditions.visibility_of_element_located((By.CSS_SELECTOR, f'[data-testid="{testid}"]')),
        message=f"Elemento visível esperado: {testid}",
    )


def add_from_catalog(driver, sku, quantity=1):
    field = visible(driver, f"quantity-{sku}")
    field.clear()
    field.send_keys(str(quantity))
    visible(driver, f"add-{sku}").click()


def fill_checkout(driver, name, email):
    visible(driver, "checkout-link").click()
    visible(driver, "checkout-name").send_keys(name)
    visible(driver, "checkout-email").send_keys(email)


@pytest.mark.caso("Exibir catálogo e preços")
def test_catalogo_exibe_produtos_e_precos(driver, store_url):
    driver.get(store_url)
    assert visible(driver, "price-cafe").text == "R$ 34,90"
    assert visible(driver, "price-filtro").text == "R$ 18,90"
    assert visible(driver, "price-caneca").text == "R$ 25,90"
    assert visible(driver, "cart-count").text == "0"


@pytest.mark.caso("Somar quantidades e subtotais no carrinho")
def test_carrinho_soma_itens(driver, store_url):
    driver.get(store_url)
    add_from_catalog(driver, "cafe", quantity=2)
    visible(driver, "catalog-link").click()
    add_from_catalog(driver, "filtro")
    assert "2 un." in visible(driver, "line-cafe").text
    assert visible(driver, "cart-count").text == "3"
    assert visible(driver, "cart-total").text == "R$ 88,70"


@pytest.mark.caso("Remover o último produto do carrinho")
def test_remove_ultimo_item(driver, store_url):
    driver.get(store_url)
    add_from_catalog(driver, "cafe")
    visible(driver, "remove-cafe").click()
    assert visible(driver, "cart-empty").text == "Seu carrinho está vazio."
    assert visible(driver, "cart-count").text == "0"
    assert not driver.find_elements(By.CSS_SELECTOR, '[data-testid="checkout-link"]')


@pytest.mark.caso("Impedir checkout com carrinho vazio")
def test_checkout_exige_itens(driver, store_url):
    driver.get(f"{store_url}/finalizar")
    assert visible(driver, "cart-empty").is_displayed()
    assert driver.current_url == f"{store_url}/carrinho"


@pytest.mark.caso("Rejeitar e-mail de checkout fora do formato esperado")
def test_checkout_valida_email(driver, store_url):
    driver.get(store_url)
    add_from_catalog(driver, "cafe")
    fill_checkout(driver, "Joana Demo", "joana@localhost")
    visible(driver, "confirm-order").click()
    alert = WebDriverWait(driver, 5).until(
        conditions.visibility_of_element_located((By.CSS_SELECTOR, '[role="alert"]')),
    )
    assert "e-mail válido" in alert.text
    assert visible(driver, "checkout-total").text == "R$ 34,90"


@pytest.mark.caso("Manter o total do carrinho na confirmação")
def test_confirmacao_mantem_total_do_carrinho(driver, store_url):
    driver.get(store_url)
    add_from_catalog(driver, "cafe", quantity=2)
    expected = visible(driver, "cart-total").text
    assert expected == "R$ 69,80"
    fill_checkout(driver, "Joana Demo", "joana@example.test")
    assert visible(driver, "checkout-total").text == expected
    visible(driver, "confirm-order").click()
    assert visible(driver, "confirmation").text == "Pedido confirmado"
    charged = visible(driver, "confirmed-total").text
    assert charged == expected, f"Total esperado {expected}. Total cobrado {charged}."
    assert visible(driver, "cart-count").text == "0"
