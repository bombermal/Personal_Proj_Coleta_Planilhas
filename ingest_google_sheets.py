import os
import json
import logging
import io
from datetime import datetime
from dotenv import load_dotenv
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import boto3
from botocore.exceptions import ClientError

# ===================== CONFIGURAÇÃO =====================
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Google
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_SERVICE_ACCOUNT_JSON')
SPREADSHEET_ID = os.getenv('GOOGLE_SPREADSHEET_ID')

# ===== LISTA DE ABAS QUE DESEJA PROCESSAR =====
abas_str = os.getenv('SHEET_ABAS', 'Extrato')
ABAS_PARA_PROCESSAR = [aba.strip() for aba in abas_str.split(',') if aba.strip()]

# MinIO
MINIO_ENDPOINT = os.getenv('MINIO_ENDPOINT')
MINIO_ACCESS_KEY = os.getenv('MINIO_ACCESS_KEY')
MINIO_SECRET_KEY = os.getenv('MINIO_SECRET_KEY')
BUCKET_NAME = os.getenv('BUCKET_NAME')

SHEETS_SCOPE = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive.readonly'
]

# ===================== CONEXÕES =====================

def autenticar_google():
    """Autentica no Google Sheets e Drive."""
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        SERVICE_ACCOUNT_FILE, SHEETS_SCOPE
    )
    sheets_client = gspread.authorize(creds)
    drive_service = build('drive', 'v3', credentials=creds)
    return sheets_client, drive_service

def conectar_minio():
    """Retorna cliente S3 para o MinIO."""
    return boto3.client(
        's3',
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        verify=False
    )

# ===================== LEITURA DA ABA =====================

def ler_aba(sheets_client, nome_aba):
    """Lê uma aba e retorna dados + metadados."""
    try:
        sheet = sheets_client.open_by_key(SPREADSHEET_ID).worksheet(nome_aba)
        # Se a aba tiver cabeçalho com colunas vazias, use expected_headers
        # Exemplo: records = sheet.get_all_records(expected_headers=['col1','col2',...])
        records = sheet.get_all_records()
        return {
            "data_coleta": datetime.now().isoformat(),
            "total_registros": len(records),
            "dados": records
        }
    except Exception as e:
        logger.error(f"Erro ao ler aba '{nome_aba}': {e}")
        return None

# ===================== DOWNLOAD XLSX =====================

def baixar_xlsx(drive_service):
    """Baixa a planilha completa em formato .xlsx."""
    try:
        request = drive_service.files().export_media(
            fileId=SPREADSHEET_ID,
            mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
            logger.info(f"Download XLSX: {int(status.progress() * 100)}%")
        return fh.getvalue()
    except Exception as e:
        logger.error(f"Erro ao baixar XLSX: {e}")
        return None

# ===================== UPLOAD MINIO =====================

def upload_json(minio_client, dados, prefix, nome_arquivo):
    """Faz upload de dados JSON para o MinIO."""
    agora = datetime.now()
    key = f"bronze/google_sheets/{prefix}/{agora.year}/{str(agora.month).zfill(2)}/{str(agora.day).zfill(2)}/{nome_arquivo}"
    try:
        minio_client.put_object(
            Bucket=BUCKET_NAME,
            Key=key,
            Body=json.dumps(dados, ensure_ascii=False, indent=2).encode('utf-8'),
            ContentType='application/json'
        )
        logger.info(f"Upload JSON OK: {key}")
    except ClientError as e:
        logger.error(f"Erro no upload JSON: {e}")

def upload_xlsx(minio_client, conteudo, nome_arquivo):
    """Faz upload do arquivo XLSX para o MinIO."""
    agora = datetime.now()
    key = f"bronze/google_sheets/backup_xlsx/{agora.year}/{str(agora.month).zfill(2)}/{str(agora.day).zfill(2)}/{nome_arquivo}"
    try:
        minio_client.put_object(
            Bucket=BUCKET_NAME,
            Key=key,
            Body=conteudo,
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        logger.info(f"Upload XLSX OK: {key}")
    except ClientError as e:
        logger.error(f"Erro no upload XLSX: {e}")

# ===================== FUNÇÃO PRINCIPAL =====================

def main():
    logger.info("=== INGESTÃO GOOGLE SHEETS (BRONZE) ===")
    
    # Autenticar
    sheets_client, drive_service = autenticar_google()
    minio_client = conectar_minio()
    
    # Processar cada aba da lista
    for aba in ABAS_PARA_PROCESSAR:
        logger.info(f"Lendo aba '{aba}'...")
        dados = ler_aba(sheets_client, aba)
        if dados:
            # Gera nome do arquivo: ex: extrato_2026-08-16.json
            nome_arquivo = f"{aba.lower()}_{datetime.now().strftime('%Y-%m-%d')}.json"
            upload_json(minio_client, dados, aba.lower(), nome_arquivo)
        else:
            logger.warning(f"⚠️ Aba '{aba}' não foi lida corretamente. Pulando.")
    
    # Backup XLSX (sempre salvar)
    logger.info("Baixando planilha completa em XLSX...")
    xlsx_content = baixar_xlsx(drive_service)
    if xlsx_content:
        upload_xlsx(minio_client, xlsx_content, f"planilha_completa_{datetime.now().strftime('%Y-%m-%d')}.xlsx")
    
    logger.info("=== INGESTÃO CONCLUÍDA ===")

if __name__ == '__main__':
    main()