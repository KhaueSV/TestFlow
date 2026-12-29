# TestFlow

O TestFlow executa suítes de navegador e organiza as evidências por projeto. A suíte **Estação Café** demonstra seis testes do catálogo à confirmação. A suíte **LoreDex** valida fluxos reais de uma cópia local do aplicativo Laravel e React. Cada execução produz um relatório HTML, um arquivo JUnit XML, metadados em JSON e o log do Pytest. Quando há um navegador disponível, o Selenium captura a tela nos casos com falha e nos pontos de evidência marcados pela suíte.

![Histórico do TestFlow com uma execução aprovada e uma regressão observada](docs/painel.png)

[Ver o diagnóstico da loja](docs/execucao.png) · [Abrir o relatório HTML da loja](docs/relatorio-exemplo.html) · [Ler o relatório técnico do simulado LoreDex](docs/relatorio-tecnico.md)

## Execute o simulado LoreDex

Prepare um checkout de [KhaueSV/LoreDex](https://github.com/KhaueSV/LoreDex) com Git, PHP CLI com `pdo_sqlite`, Composer e Node.js compatível com o Vite. Na pasta do LoreDex, rode `composer install`, `npm ci` e `npm run build`. Use o build do Vite em `public/build`.

O TestFlow prepara uma cópia temporária com SQLite e sessões locais. As migrações rodam nessa cópia, e o servidor embutido do PHP atende somente no loopback. O servidor e os arquivos temporários são encerrados ao sair da fixture.

Use `python -m testflow run --suite ambas --checkout CAMINHO` para executar as duas suítes em paralelo. Cada uma cria sua própria execução e publica seus próprios artefatos. O cenário escolhido se aplica ao Estação Café, enquanto o LoreDex usa o cenário normal.

Na pasta do TestFlow, com as dependências de teste instaladas, execute o perfil abaixo. Substitua `..\LoreDex` pelo caminho da sua cópia.

```powershell
.\.venv\Scripts\python.exe -m testflow run --suite loredex --checkout ..\LoreDex
.\.venv\Scripts\python.exe -m testflow dashboard
```

O perfil registra o commit consultado, aplica as migrações em um SQLite temporário e atende o navegador em uma porta local. O servidor de teste serve os recursos do Vite e executa `public/index.php` por PHP CGI nas rotas do Laravel. No painel, selecione **LoreDex** para consultar os casos e baixar os artefatos. Os passos e o resultado do simulado entregue estão no relatório técnico. O fluxo Docker abaixo executa a suíte de demonstração da loja.

## Experimente no Windows

Com o Python 3.14 e o Google Chrome instalados, abra o PowerShell na pasta do projeto.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m testflow run
```

O primeiro comando de execução deve terminar com **6 de 6 testes aprovados**. O Selenium Manager pode baixar um ChromeDriver compatível na primeira vez. A loja é iniciada pela suíte em uma porta local temporária.

Agora execute o mesmo conjunto de testes com a falha proposital.

```powershell
.\.venv\Scripts\python.exe -m testflow run --cenario regressao
$LASTEXITCODE
```

Esse cenário deve terminar com **5 de 6 testes aprovados** e código de saída **1**. A confirmação exibe R$ 74,80 para um carrinho de R$ 69,80. O teste usa a mesma regra nos dois cenários e demonstra como uma alteração no valor final aparece no relatório.

Abra o painel e acesse [TestFlow no navegador](http://127.0.0.1:8090/).

```powershell
.\.venv\Scripts\python.exe -m testflow dashboard
```

No painel, filtre por **Com falhas** e abra **Regressão simulada**. Confira o diagnóstico com o valor esperado e o observado, abra a captura e baixe o relatório HTML. Se você executar a suíte em outro terminal, atualize a página para ver a nova execução. As execuções são iniciadas pela linha de comando ou pelo CI, e o painel consulta os registros gravados.

Em Linux ou macOS, use `python3` para criar o ambiente e substitua `.\.venv\Scripts\python.exe` por `.venv/bin/python`. Se o ChromeDriver já estiver instalado e for compatível com o navegador, defina `TESTFLOW_CHROMEDRIVER` com o executável. [Documentação do Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/)

## Rode com Docker Compose

Com o Docker em execução, rode os comandos abaixo na pasta do projeto.

```sh
docker compose up --build --wait dashboard
docker compose run --build --rm runner run
docker compose run --rm runner run --cenario regressao
```

O endereço do painel também é [127.0.0.1:8090](http://127.0.0.1:8090/). O contêiner executor já inclui Chromium e ChromeDriver. A loja e o navegador dos testes se comunicam pelo loopback do contêiner executor. O volume `artifacts` conserva o histórico entre execuções. Use `docker compose down` para encerrar o painel e preservar o volume.

Para copiar as evidências do volume para a pasta local, mantenha o painel em execução e rode `docker compose cp dashboard:/app/artifacts/. ./artifacts`. Também é possível baixar cada arquivo diretamente pelo painel. [Referência do Docker Compose](https://docs.docker.com/reference/cli/docker/compose/)

## O que os testes cobrem

| Caso | Evidência esperada |
| --- | --- |
| Exibir o catálogo | Três produtos com preços definidos e carrinho vazio no início. |
| Somar itens | Dois cafés e um filtro totalizam R$ 88,70. |
| Remover o último item | O carrinho volta ao estado vazio e esconde a opção de checkout. |
| Bloquear checkout vazio | A rota de checkout encaminha de volta ao carrinho. |
| Validar e-mail | O checkout exibe o erro de validação e conserva o total do pedido. |
| Manter o total na confirmação | O valor cobrado deve ser igual ao exibido no carrinho. |

Cada caso recebe um navegador novo para isolar o estado do carrinho. Os testes localizam componentes com atributos `data-testid` e esperam explicitamente até que fiquem visíveis. A loja usa dados fictícios e calcula preços em centavos inteiros. [Esperas explícitas no Selenium](https://www.selenium.dev/documentation/webdriver/waits/)

## Como a execução funciona

```mermaid
flowchart LR
    C["CLI ou GitHub Actions"] --> P["Pytest"]
    P --> S["Selenium e ChromeDriver"]
    S --> L["Loja de demonstração"]
    P --> R["HTML, JUnit, JSON, log e PNG"]
    R --> D["Painel Flask"]
```

1. `python -m testflow run` cria um diretório temporário e chama a suíte de navegador via Pytest.
2. A configuração da suíte inicia a loja de demonstração. O ChromeDriver abre o Chrome em modo headless e o Selenium executa os seis casos.
3. O plugin trata os resultados de preparação, execução e encerramento. Em uma falha com o navegador disponível, salva um PNG antes do encerramento da sessão.
4. O executor consolida os casos e grava o relatório. Só depois publica o diretório da execução, para o painel carregar registros completos.
5. O painel ordena as execuções pelo horário e mostra as 30 mais recentes que correspondem aos filtros de suíte e estado. Os totais incluem todo o histórico da suíte selecionada.

| Estado do caso | Significado |
| --- | --- |
| **Passou** | As etapas executadas terminaram com sucesso. |
| **Falhou** | A execução do teste terminou com falha. |
| **Erro** | A preparação ou o encerramento encontrou um erro, ou o WebDriver atingiu um tempo limite antes de executar uma verificação conclusiva. |
| **Ignorado** | O Pytest marcou o caso como ignorado. |

| Arquivo por execução | Uso |
| --- | --- |
| `report.html` | Relatório independente. As capturas são incorporadas e podem ser lidas offline. |
| `junit.xml` | Formato de resultados do Pytest para ferramentas de integração contínua. |
| `run.json` | Dados da execução e dos casos, consumidos pelo painel. |
| `pytest.log` | Saída capturada do Pytest. É o primeiro arquivo a consultar quando a suíte não consegue iniciar. |
| `screenshots/*.png` | Imagens produzidas nos casos com falha e navegador disponível. |

## Estrutura do código

| Arquivo | Responsabilidade |
| --- | --- |
| `testflow/demo.py` | Catálogo, carrinho e o fluxo de compra da loja de demonstração. |
| `tests/browser/test_checkout.py` | Seis casos Selenium com dados e resultados verificáveis. |
| `tests/browser/conftest.py` | Inicializa a loja local para a suíte Estação Café. |
| `tests/conftest.py` | Controla a sessão do Chrome e encerra os recursos depois de cada teste. |
| `tests/loredex/test_library.py` | Casos de cadastro, sessão, biblioteca e filtros do LoreDex. |
| `testflow/loredex.py` | Registra a revisão Git, migra o SQLite temporário e gerencia o servidor do simulado. |
| `testflow/pytest_plugin.py` | Coleta os resultados e as capturas no momento da falha. |
| `testflow/run-schema.json` | Contrato validado antes de publicar um resultado e na leitura do histórico. |
| `testflow/runner.py` | Inicia o Pytest, consolida os resultados e publica os artefatos. |
| `testflow/dashboard.py` | Carrega o histórico, aplica filtros e entrega os relatórios e as capturas. |
| `testflow/reports.py` | Empacota as imagens e renderiza o relatório HTML independente. |

Para adicionar um caso da loja, use `tests/browser/` e as fixtures `driver` e `store_url`. No LoreDex, use `tests/loredex/` e a fixture `loredex_url`. Marque o título legível com `@pytest.mark.caso("Descrição do comportamento")` e use `@pytest.mark.evidencia` quando quiser registrar uma captura também na aprovação. Se o número de casos da loja mudar, atualize as contagens correspondentes no CI.

## Testes e GitHub Actions

O comando abaixo executa os testes rápidos da loja, do painel, dos relatórios e da classificação de resultados.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit -q
```

O workflow `.github/workflows/ci.yml` roda em pushes e pull requests. Ele executa os testes unitários, exige a aprovação da suíte normal e confirma que a regressão conhecida produziu uma única falha com captura. Os arquivos gerados ficam disponíveis como **testflow-relatorios** na página da execução do GitHub Actions. [Documentação de artefatos do GitHub Actions](https://github.com/actions/upload-artifact)

### Configuração

| Variável | Uso |
| --- | --- |
| `TESTFLOW_ARTIFACTS` | Pasta dos registros, `artifacts/` por padrão. Defina o mesmo caminho no executor e no painel ao substituir o padrão. |
| `TESTFLOW_CHROME` | Caminho opcional do binário do Chrome ou Chromium. |
| `TESTFLOW_CHROMEDRIVER` | Caminho opcional do ChromeDriver instalado. |
| `TESTFLOW_PORT` | Porta padrão do painel, `8090`. Também pode ser definida com `dashboard --port`. |
| `TESTFLOW_TIMEZONE` | Fuso IANA para exibição. O padrão é `America/Sao_Paulo`. Os registros são gravados em UTC. |

## Publicação no GitHub

Crie um repositório vazio e substitua `URL_DO_REPOSITORIO` pelo endereço dele. O `.gitignore` cobre o ambiente virtual e os relatórios gerados localmente.

```sh
git init -b main
git add .
git commit -m "Adiciona TestFlow"
git remote add origin URL_DO_REPOSITORIO
git push -u origin main
```

Na apresentação do projeto, mostre as duas execuções, abra o diagnóstico da regressão e compare o total esperado com o valor que aparece na captura. Isso demonstra como a automação transforma uma diferença que o usuário veria em uma evidência útil para investigar a causa.
