from secrets import token_hex, token_urlsafe
from warnings import warn

import pytest
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as conditions
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait

LIBRARY = (By.CSS_SELECTOR, "div.filter-bar[role='search']")
APPLICATION = (By.CSS_SELECTOR, "input[placeholder='E-mail'], div.filter-bar[role='search']")
EMAIL = (By.CSS_SELECTOR, "input[placeholder='E-mail']")
PASSWORD = (By.CSS_SELECTOR, "input[placeholder='Senha']")
TITLE_FILTER = (By.CSS_SELECTOR, "div.filter-bar input")
FORMAT_FILTER = (By.XPATH, "//div[@role='search']//select[option[normalize-space()='Qualquer Formato']]")
SYNOPSIS = "Sem sinopse disponível."


def visible(driver, locator):
    return WebDriverWait(driver, 8).until(conditions.visibility_of_element_located(locator))


def button(driver, text):
    return WebDriverWait(driver, 8).until(
        conditions.element_to_be_clickable((By.XPATH, f"//button[normalize-space()='{text}']")),
    )


def work_title(title):
    return By.XPATH, f"//article[contains(@class,'loredex-card')]//h3[normalize-space()='{title}']"


def navigate(driver, base_url):
    for attempt in range(3):
        driver.get(f"{base_url}/?testflow={token_hex(4)}")
        try:
            WebDriverWait(driver, 6).until(
                conditions.visibility_of_element_located(APPLICATION),
                message="A interface do LoreDex não ficou disponível.",
            )
            return
        except TimeoutException:
            if attempt == 2:
                raise
            warn("O navegador repetiu a navegação inicial porque a interface ainda não carregou.", stacklevel=2)


def register(driver, base_url, name="Leitor TestFlow"):
    if not driver.current_url.startswith(f"{base_url}/"):
        navigate(driver, base_url)
    button(driver, "Criar uma conta").click()
    email, password = f"qa-{token_hex(4)}@example.test", token_urlsafe(15)
    visible(driver, (By.CSS_SELECTOR, "input[placeholder='Nome']")).send_keys(name)
    visible(driver, EMAIL).send_keys(email)
    visible(driver, PASSWORD).send_keys(password)
    button(driver, "Criar conta").click()
    visible(driver, LIBRARY)
    return email, password


def login(driver, email, password):
    field = visible(driver, EMAIL)
    field.clear()
    field.send_keys(email)
    visible(driver, PASSWORD).send_keys(password)
    button(driver, "Entrar").click()


def logout(driver):
    visible(driver, (By.CSS_SELECTOR, "button[aria-label='Menu do usuário']")).click()
    button(driver, "Sair").click()
    button(driver, "Sim, sair").click()
    visible(driver, EMAIL)


def open_new_tab(driver, base_url):
    driver.switch_to.new_window("tab")
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["https://*"]})
    navigate(driver, base_url)


def add_manual(driver, base_url, title, format_name="manga"):
    button(driver, "+ Cadastro Manual").click()
    dialog = visible(driver, (By.CSS_SELECTOR, ".modal-bg .modal form"))
    dialog.find_element(By.CSS_SELECTOR, "input[type='text'][required]").send_keys(title)
    Select(dialog.find_elements(By.CSS_SELECTOR, "select")[0]).select_by_value(format_name)
    dialog.find_element(By.CSS_SELECTOR, "input[type='number']").send_keys("12")
    dialog.find_element(By.CSS_SELECTOR, "input[placeholder='https://link.com/foto.jpg']").send_keys(
        f"{base_url}/logo.png",
    )
    dialog.find_element(By.CSS_SELECTOR, "textarea[required]").send_keys(SYNOPSIS)
    button(driver, "Salvar no Banco").click()
    WebDriverWait(driver, 8).until(conditions.invisibility_of_element_located((By.CSS_SELECTOR, ".modal-bg")))
    return visible(driver, work_title(title))


@pytest.mark.caso("LD-01 · Criar conta e preservar sessão em nova aba")
def test_cadastro_e_sessao(driver, loredex_url):
    register(driver, loredex_url)
    open_new_tab(driver, loredex_url)
    assert visible(driver, LIBRARY).is_displayed()
    assert not driver.find_elements(*EMAIL)


@pytest.mark.caso("LD-02 · Exibir mensagem de credenciais inválidas")
def test_login_invalido(driver, loredex_url):
    navigate(driver, loredex_url)
    login(driver, f"qa-{token_hex(4)}@example.test", token_urlsafe(15))
    assert "Email ou senha incorretos." in visible(driver, (By.CSS_SELECTOR, ".login-error")).text
    assert not driver.find_elements(*LIBRARY)


@pytest.mark.caso("LD-03 · Encerrar sessão e entrar novamente")
def test_logout_e_retorno(driver, loredex_url):
    email, password = register(driver, loredex_url)
    logout(driver)
    assert visible(driver, EMAIL).is_displayed()
    assert not driver.find_elements(*LIBRARY)
    login(driver, email, password)
    assert visible(driver, LIBRARY).is_displayed()


@pytest.mark.evidencia
@pytest.mark.caso("LD-04 · Cadastrar obra e conferir detalhes em nova aba")
def test_obra_manual_persiste(driver, loredex_url):
    register(driver, loredex_url)
    title = "Atlas do Horizonte QA"
    add_manual(driver, loredex_url, title)
    open_new_tab(driver, loredex_url)
    heading = visible(driver, work_title(title))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", heading)
    WebDriverWait(driver, 8).until(conditions.element_to_be_clickable(work_title(title))).click()
    details = visible(driver, (By.CSS_SELECTOR, ".details-modal"))
    assert title in details.text
    assert "12 capítulos" in details.text.casefold()
    assert SYNOPSIS in details.text


@pytest.mark.evidencia
@pytest.mark.caso("LD-05 · Filtrar biblioteca por título e limpar filtros")
def test_busca_titulo_e_limpeza(driver, loredex_url):
    register(driver, loredex_url)
    visible_title, hidden_title = "Aurora dos Mapas QA", "Nebulosa dos Ventos QA"
    add_manual(driver, loredex_url, visible_title)
    add_manual(driver, loredex_url, hidden_title)
    visible(driver, TITLE_FILTER).send_keys("Aurora dos Mapas")
    WebDriverWait(driver, 8).until(conditions.invisibility_of_element_located(work_title(hidden_title)))
    assert visible(driver, work_title(visible_title)).is_displayed()
    button(driver, "Limpar filtros").click()
    assert visible(driver, work_title(hidden_title)).is_displayed()


@pytest.mark.caso("LD-06 · Manter a biblioteca pessoal de cada leitor")
def test_biblioteca_por_conta(driver, loredex_url):
    owner, password = register(driver, loredex_url, "Leitor A")
    first_title, second_title = "Acervo Individual A QA", "Acervo Individual B QA"
    add_manual(driver, loredex_url, first_title)
    logout(driver)
    register(driver, loredex_url, "Leitor B")
    add_manual(driver, loredex_url, second_title)
    assert visible(driver, work_title(second_title)).is_displayed()
    assert not driver.find_elements(*work_title(first_title))
    logout(driver)
    login(driver, owner, password)
    assert visible(driver, work_title(first_title)).is_displayed()
    assert not driver.find_elements(*work_title(second_title))


@pytest.mark.caso("LD-07 · Oferecer filtro para Webnovel cadastrado")
def test_filtro_por_webnovel(driver, loredex_url):
    register(driver, loredex_url)
    title = "Cronicas do Portal QA"
    add_manual(driver, loredex_url, title, format_name="webnovel")
    card = visible(driver, work_title(title)).find_element(By.XPATH, "./ancestor::article")
    assert card.find_element(By.CSS_SELECTOR, ".badge.type").text.casefold() == "webnovel"
    formats = Select(visible(driver, FORMAT_FILTER))
    names = [option.text for option in formats.options]
    assert "Webnovel" in names, f"Obra exibida como Webnovel. Opções do filtro de formato: {names}."
    formats.select_by_visible_text("Webnovel")
    assert visible(driver, work_title(title)).is_displayed()
