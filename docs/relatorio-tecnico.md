# Relatório técnico · TestFlow, LoreDex e CyberShield

Revisão testada do LoreDex em [`e537b48a2611992aa32aea31ffe02c0e83e92270`](https://github.com/KhaueSV/LoreDex/commit/e537b48a2611992aa32aea31ffe02c0e83e92270).

**Resultado da execução `3ff588dc` em 23/11/2026.** Seis aprovações, uma falha funcional e zero erros de execução. O navegador repetiu o carregamento inicial do caso LD-01 uma vez, após o qual o caso passou. O Pytest retornou código `1` pela falha em LD-07.

[Relatório HTML com imagens](loredex/report.html) · [Captura de LD-07](loredex/ld-07.png) · [Painel da execução](loredex/painel.png) · [JUnit XML](loredex/junit.xml) · [Registro JSON](loredex/run.json) · [Log do Pytest](loredex/pytest.log)

## Objetivo e entregas

O trabalho ampliou os dois projetos de portfólio e usou o TestFlow para verificar, pelo navegador, uma cópia local do LoreDex. O critério foi produzir evidências que outra pessoa consiga revisar e uma suíte que possa ser executada novamente após mudanças de código.

| Entrega | O que foi implementado |
| --- | --- |
| **TestFlow** | Perfil de teste para o LoreDex, identificação da revisão Git, filtro de suíte no painel e capturas também em pontos de evidência de casos aprovados. |
| **Simulado LoreDex** | Sete casos de navegador para cadastro, autenticação, biblioteca pessoal e filtros. Os testes usam a interface do React e o backend Laravel do commit registrado. |
| **CyberShield Scanner** | Comparação temporal de verificações, download JSON com transições e revisão da verificação de HSTS ambíguo. |

## Ambiente do simulado LoreDex

| Item | Ambiente |
| --- | --- |
| Código da aplicação | Cópia dedicada do commit acima, obtido de `main`. |
| Backend | PHP CLI 8.5.0 nas migrações, PHP CGI 8.5.9 nas requisições, Laravel 13.34.0 e Sanctum da resolução do `composer.lock`. |
| Frontend | Node.js 24.18.1, instalação pelo `package-lock.json` e build Vite 8.2.2. |
| Navegador | Chrome 157.0.8103.79 headless, ChromeDriver 157.0.8103.78 e Selenium 4.54.0. |
| Executor | Python 3.14.4 e Pytest 9.2.0. |
| Dados | SQLite temporário, criado e migrado antes dos casos. Contas, títulos e senhas gerados para a execução. |
| Comunicação | Servidor de teste em `127.0.0.1`, em uma porta temporária. |

O executor define a configuração Laravel para o processo de teste, gera uma chave de aplicação temporária e inicia o servidor depois de executar as migrações. O teste espera a rota `/up` antes de abrir o navegador. Cada caso recebe uma sessão Chrome nova. As contas de teste usam o domínio reservado `example.test` e a suíte usa títulos sintéticos, capas locais e número de capítulos conhecido. As sinopses usam a descrição padrão do aplicativo para tornar o fluxo manual independente das chamadas de tradução.

O servidor de teste entrega JavaScript, CSS e imagens da pasta pública. As rotas dinâmicas são executadas pelo ponto de entrada `public/index.php` via PHP CGI, com o bootstrap, as rotas e os middlewares do próprio Laravel. O perfil usa o WebDriver para impedir que fontes e outros recursos HTTPS externos bloqueiem os fluxos locais. A execução por CGI foi adotada depois de investigar carregamentos incompletos no servidor integrado do PHP neste Windows. [Manual do servidor integrado do PHP](https://www.php.net/manual/en/features.commandline.webserver.php)

A suíte permite até três tentativas de navegação para obter a primeira tela, antes de preencher ou enviar formulários. Cada repetição emite um aviso no log. Um tempo limite do WebDriver é classificado como **Erro** no painel. Uma asserção que compara o resultado observado com o esperado permanece como **Falhou**. O JUnit preserva a classificação original do Pytest.

O npm precisou da cadeia de confiança do Windows neste ambiente. Para o Composer, a preparação local reaproveitou os arquivos de distribuição dos commits do `composer.lock` baixados pelo GitHub com TLS ativo. Os caches do Laravel foram direcionados para a área temporária da execução após a verificação de escrita falhar no diretório de trabalho. Essa preparação preservou o código versionado do commit. A execução local do Chrome usou as opções de navegador do executor de contêiner por causa das restrições de inicialização do ambiente.

## Matriz de casos

| ID | Preparação e ação | Resultado esperado | Resultado |
| --- | --- | --- | --- |
| LD-01 | Criar uma conta e abrir o LoreDex em uma nova aba no mesmo perfil Chrome. | A biblioteca continua visível e a tela de login não reaparece. | Passou |
| LD-02 | Enviar credenciais fictícias de uma conta inexistente. | A interface exibe a mensagem de erro e a biblioteca permanece indisponível. | Passou |
| LD-03 | Criar conta, sair pelo menu e entrar novamente. | Após sair, a tela de login aparece. Com a conta válida, a biblioteca volta a ser exibida. | Passou |
| LD-04 | Cadastrar uma obra manualmente com 12 capítulos, abrir outra aba e consultar os detalhes. | O registro continua visível e preserva título, capítulos e sinopse. | Passou |
| LD-05 | Cadastrar duas obras, buscar uma pelo título e limpar os filtros. | A busca mantém só a obra correspondente. Limpar o filtro restaura a outra obra. | Passou |
| LD-06 | Criar duas contas e adicionar uma obra distinta em cada uma. Encerrar a segunda sessão e voltar à conta original. | Cada conta vê a própria obra nos carrosséis da biblioteca. | Passou |
| LD-07 | Cadastrar uma Webnovel pelo formulário e examinar as opções do filtro de formato. | A obra recebe o rótulo Webnovel e o filtro oferece essa opção e a exibe quando selecionada. | Falhou |

Asserções de título usam os cartões da biblioteca. Casos de persistência abrem outra aba para carregar uma nova instância da interface. O isolamento avaliado em LD-06 é o comportamento da biblioteca visível no fluxo normal. A suíte cobre Chrome desktop e SQLite. Idiomas, dispositivos, usuários administrativos, MySQL, integrações AniList/Jikan/MangaDex e configuração de produção ficam fora do escopo desta execução.

## Falha funcional LD-07

A biblioteca exibe a obra como Webnovel e o seletor de formato omite essa opção.

1. Entre com uma conta de teste e abra **Cadastro Manual**.
2. Preencha uma obra temporária com o formato **Webnovel**, 12 capítulos e uma sinopse.
3. Salve e confira o rótulo **WEBNOVEL** no cartão da biblioteca.
4. Abra o seletor **Qualquer Formato** na seção **Filtrar Minha Biblioteca**.

**Esperado.** O seletor oferece **Webnovel** e permite exibir os títulos desse formato.

**Observado.** As opções eram **Qualquer Formato**, **Novel** e **Mangá**. O cartão já exibia **WEBNOVEL**. O erro ocorreu no seletor da biblioteca, depois do cadastro bem-sucedido.

**Impacto.** Quem tem Webnovels consegue encontrá-las pelo título, mas não consegue isolar esse formato pelo seletor.

**Ponto no código.** A comparação normaliza o tipo da obra para maiúsculas. O seletor do cadastro já oferece `webnovel`, enquanto o seletor da biblioteca lista apenas os valores gerais, Novel e Mangá. Uma opção com valor `WEBNOVEL` atenderia ao critério existente. A confirmação da correção é a aprovação de LD-07 após a escolha visível do filtro. [Comparação de formato](https://github.com/KhaueSV/LoreDex/blob/e537b48a2611992aa32aea31ffe02c0e83e92270/resources/js/components/App.jsx#L276-L280) · [Opções da biblioteca](https://github.com/KhaueSV/LoreDex/blob/e537b48a2611992aa32aea31ffe02c0e83e92270/resources/js/components/App.jsx#L673-L677) · [Opções de cadastro](https://github.com/KhaueSV/LoreDex/blob/e537b48a2611992aa32aea31ffe02c0e83e92270/resources/js/components/App.jsx#L890-L894)

## Implementação no TestFlow

| Arquivo | Mudança técnica |
| --- | --- |
| `testflow/__main__.py` | Expõe `--suite loredex --checkout CAMINHO`. O argumento é um diretório de uma cópia do repositório. |
| `testflow/loredex.py` | Lê `git rev-parse HEAD` e o estado de arquivos versionados. Prepara um banco isolado e gerencia o servidor local com PHP CGI. |
| `testflow/runner.py` | Roteia a execução ao conjunto de testes e adiciona `suite` e `source` ao registro. Publica os arquivos só após gerar o resultado. |
| `testflow/pytest_plugin.py` | Mantém a captura na falha e registra também capturas de casos aprovados marcados com `@pytest.mark.evidencia`. |
| `testflow/records.py` | Reconhece os dois perfis. Registros anteriores sem `suite` são exibidos como Estação Café. |
| `tests/loredex/test_library.py` | Define os sete fluxos com Selenium e usa esperas explícitas e dados novos por conta. |
| `testflow/dashboard.py` | Aplica filtros independentes de suíte e estado e disponibiliza o relatório, o JUnit XML, o JSON, o log e as imagens daquela execução. |

```mermaid
flowchart LR
    A["CLI do TestFlow"] --> B["Pytest seleciona a suíte LoreDex"]
    B --> C["Migra SQLite e inicia PHP local"]
    B --> D["Selenium abre a aplicação"]
    D --> E["React e Laravel executam os fluxos"]
    B --> F["HTML, JUnit, JSON, log e capturas"]
    F --> G["Painel por suíte e resultado"]
```

## Implementação no CyberShield

O histórico compara apenas registros do mesmo identificador e da mesma URL cadastrada. O SQLite usa um índice por `service_id`, `url` e `id` para encontrar a execução anterior. O código alinha as verificações por critério. Em ordem, Revisar e Falhou formam uma escala de estado. Se uma checagem deixou de ser avaliável, o relatório registra mudança de evidência sem contabilizá-la como recuperação.

O endpoint local `GET /runs/<id>/report.json` entrega os resultados e a comparação. A verificação HSTS exige um único `max-age` positivo para considerar o cabeçalho em ordem. Diretivas duplicadas, cabeçalhos combinados ou valores não reconhecidos pedem revisão. [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797.html#section-6.1)

Em um teste controlado no navegador, adicionar quatro controles de cabeçalho na mesma URL reduziu a contagem de cinco para um ponto de revisão. O JSON registrou quatro recuperações. O único ponto restante indica o uso de HTTP no laboratório. A suíte executada passou em 35 testes. Os quatro casos de integração HTTPS por rede local ficaram fora da validação neste ambiente devido à inspeção de certificados. Os testes TLS em memória foram executados.

## Reproduza o simulado

Em uma pasta dedicada, use Git, `php` e `php-cgi` com `pdo_sqlite`, Composer, Node.js e Chrome. Prepare o LoreDex a partir da mesma revisão.

```powershell
git clone https://github.com/KhaueSV/LoreDex.git
Set-Location LoreDex
git checkout --detach e537b48a2611992aa32aea31ffe02c0e83e92270
composer install
npm.cmd ci
npm.cmd run build
```

Em outro terminal, na pasta do TestFlow, informe a cópia dedicada e rode a suíte.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m testflow run --suite loredex --checkout ..\LoreDex
.\.venv\Scripts\python.exe -m testflow dashboard
```

Abra [o painel local](http://127.0.0.1:8090) e selecione **LoreDex**. Cada execução fica em `artifacts/<id>/`. O código de saída ajuda a detectar falhas em automações. O painel identifica falhas de asserção e erros de preparação pelo estado dos casos.

O README do LoreDex lista PHP 8.2, Laravel 11/12 e Node 18 como referências. Na revisão testada, o `composer.json` declara PHP `^8.3` e Laravel `^13.17`, e o Vite fixado no lockfile requer Node `^20.19.0 || >=22.12.0`. Use os manifestos do commit para escolher as versões da reprodução. [composer.json da revisão](https://github.com/KhaueSV/LoreDex/blob/e537b48a2611992aa32aea31ffe02c0e83e92270/composer.json) · [package-lock.json da revisão](https://github.com/KhaueSV/LoreDex/blob/e537b48a2611992aa32aea31ffe02c0e83e92270/package-lock.json)

## Verificação dos pacotes da entrega

O TestFlow passou em 11 testes unitários. A suíte Estação Café aprovou os seis casos no cenário normal e apresentou a falha planejada no cenário de regressão. Os arquivos Docker Compose dos dois projetos passaram na validação de configuração. A execução em contêiner ficou pendente porque o motor Docker estava indisponível no ambiente local.

O log publicado usa caminhos relativos para o código de teste. O XML publicado omite o nome do computador. As contagens, o diagnóstico de LD-07 e os dados da execução foram preservados.
