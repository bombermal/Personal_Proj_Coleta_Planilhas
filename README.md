📊 Google Sheets Ingestão para Bronze
Pipeline de ingestão automatizada de planilhas do Google Sheets para um bucket S3-compatible (MinIO / Garage), salvando os dados na camada Bronze como JSON (dados estruturados) e XLSX (backup completo).

🎯 Finalidade
Este projeto faz parte de um pipeline de dados pessoais, permitindo:

Snapshot diário da aba Extrato (append de transações financeiras).

Backup completo da planilha em formato .xlsx para recuperação futura.

Versionamento de dados estáticos (abas Contas e Cartões).

Armazenamento centralizado no MinIO, pronto para futuras camadas de processamento (Prata/Ouro).

🏗️ Arquitetura
text
┌─────────────────────────────────────────────────────────────┐
│                    Google Sheets                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐    │
│  │   Extrato    │  │   Contas    │  │   Cartões        │    │
│  │  (append)    │  │  (static)   │  │  (static)        │    │
│  └─────────────┘  └─────────────┘  └─────────────────┘    │
└──────────────────────────┬──────────────────────────────────┘
                           │ gspread + Drive API
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                Script Python (ingestão)                     │
│  - Autentica via Service Account                           │
│  - Lê as abas definidas                                   │
│  - Salva JSON estruturado (+ metadados)                    │
│  - Baixa XLSX completo                                    │
└──────────────────────────┬──────────────────────────────────┘
                           │ boto3 (S3)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                 MinIO / Garage (S3)                         │
│                                                             │
│   bucket: datalake                                         │
│   └── bronze/                                               │
│       └── google_sheets/                                    │
│           ├── extrato/                                      │
│           │   └── ano=YYYY/mes=MM/dia=DD/extrato.json      │
│           ├── contas/                                       │
│           ├── cartoes/                                      │
│           └── backup_xlsx/                                  │
│               └── planilha_completa_YYYY-MM-DD.xlsx        │
└─────────────────────────────────────────────────────────────┘
🚀 Pré-requisitos
Python 3.10+ com pip

MinIO ou Garage (S3-compatible) rodando localmente (ex.: TrueNAS)

Google Cloud Platform:

Projeto com Google Sheets API e Drive API ativadas

Service Account com credenciais JSON e permissão de acesso à planilha

Planilha do Google compartilhada com a Service Account

📁 Estrutura do Projeto
text
.
├── ingest_google_sheets.py       # Script principal
├── requirements.txt              # Dependências Python
├── .env                          # Variáveis de ambiente (não versionar)
├── example.env                   # Exemplo de variáveis
├── README.md                     # Este arquivo
├── logs/                         # Logs de execução (criado automaticamente)
└── credentials/
    └── google-sheets-service-account.json   # Chave da service account
🔧 Configuração
1. Clone o repositório
bash
git clone https://github.com/seu-usuario/google-sheets-ingestion.git
cd google-sheets-ingestion
2. Crie um ambiente virtual (opcional)
bash
python -m venv venv
source venv/bin/activate   # Linux/Mac
venv\Scripts\activate      # Windows
3. Instale as dependências
bash
pip install -r requirements.txt
4. Configure as variáveis de ambiente
Copie o arquivo de exemplo e preencha com seus dados:

bash
cp example.env .env
Edite o .env com suas credenciais (veja a seção abaixo).

5. Credenciais do Google
Coloque o arquivo JSON da service account em credentials/google-sheets-service-account.json.

Compartilhe a planilha com o e-mail da service account (permissão Editor ou Visualizador).

6. Variáveis de ambiente (.env)
env
# Google Sheets
GOOGLE_SERVICE_ACCOUNT_JSON=credentials/google-sheets-service-account.json
GOOGLE_SPREADSHEET_ID=1A2B3C4D5E6F7G8H9I0J1K2L3M4N5O6P

# Lista de abas a serem processadas (separadas por vírgula)
SHEET_ABAS=Extrato,Contas,Cartoes

# MinIO (Garage)
MINIO_ENDPOINT=http://truenas-1.lan:30186
MINIO_ACCESS_KEY=GK1234567890abcdef
MINIO_SECRET_KEY=1234567890abcdef1234567890abcdef
BUCKET_NAME=datalake
▶️ Como Executar
Modo manual (teste)
bash
python ingest_google_sheets.py
Comportamento
O script lê todas as abas listadas na variável SHEET_ABAS (definida no .env).

Para cada aba, gera um arquivo JSON com a estrutura:

json
{
  "data_coleta": "2026-08-16T16:04:25",
  "total_registros": 4070,
  "dados": [ ... ]   // lista de dicionários (linhas)
}
Faz upload do JSON no caminho: bronze/google_sheets/{aba}/ano/mes/dia/{aba}_{data}.json.

Baixa a planilha completa em formato .xlsx e salva em bronze/google_sheets/backup_xlsx/....

Personalizando as abas
No .env, edite a lista:

env
SHEET_ABAS=Extrato,Contas,Cartoes,Investimentos
📅 Agendamento (cron / TrueNAS)
Para execução automática diária, adicione uma tarefa cron no sistema (TrueNAS ou container):

bash
# Exemplo de cron (diário às 3h da manhã)
0 3 * * * cd /caminho/do/projeto && /usr/bin/python3 ingest_google_sheets.py >> logs/sheets.log 2>&1
Se estiver usando o container Ubuntu com Git, veja o script run_pipeline.sh que orquestra ambos os pipelines.

🗂️ Estrutura no MinIO (Bucket datalake)
text
datalake/
└── bronze/
    └── google_sheets/
        ├── extrato/
        │   └── 2026/
        │       └── 08/
        │           └── 16/
        │               └── extrato_2026-08-16.json
        ├── contas/
        │   └── 2026/
        │       └── 08/
        │           └── 16/
        │               └── contas_2026-08-16.json
        ├── cartoes/
        │   └── 2026/
        │       └── 08/
        │           └── 16/
        │               └── cartoes_2026-08-16.json
        └── backup_xlsx/
            └── 2026/
                └── 08/
                    └── 16/
                        └── planilha_completa_2026-08-16.xlsx
🧠 Tratamento de erros
502 (erro temporário do Google): O script tentará novamente na próxima execução. Se persistir, verifique sua conexão com a internet e o status dos serviços Google.

Cabeçalho duplicado: Se a aba tiver colunas sem nome, use o parâmetro expected_headers em get_all_records(). Exemplo:

python
records = sheet.get_all_records(expected_headers=['col1','col2','col3'])
Arquivo já existe: O script sobrescreve o arquivo do dia se executado novamente (full load). Isso é seguro e não requer checkpoint.

📌 Próximos passos (futuro)
Camada	Ação
Prata	Ler JSONs da Bronze, normalizar (converter tipos, tratar nulos, padronizar colunas) e salvar como Parquet.
Ouro	Agregações para BI (saldo mensal, gastos por categoria, etc.).
Banco de Dados	Alimentar PostgreSQL ou DuckDB para consultas rápidas.
Dashboard	Visualizar dados com Metabase, Superset ou Power BI.
🛠️ Dependências
gspread – Google Sheets API

oauth2client – autenticação Google

google-api-python-client – Drive API (download XLSX)

boto3 – MinIO S3 client

python-dotenv – variáveis de ambiente

Instale todas com:

bash
pip install -r requirements.txt
Exemplo de requirements.txt:

text
gspread>=6.0.0
oauth2client>=4.1.0
google-api-python-client>=2.100.0
boto3>=1.34.0
python-dotenv>=1.0.0
📄 Licença
Este projeto é de uso pessoal. Sinta-se à vontade para adaptar às suas necessidades.

Desenvolvido com ❤️ para automação de dados pessoais.