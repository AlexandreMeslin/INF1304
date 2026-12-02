
import json
import os
import boto3

# Configurações obtidas das variáveis de ambiente
# DB_HOST deve ser obtido em Aurora and RDS -> Databases -> mtcarsdb
# Na aba Connectivity & security, opção Endpoints
DB_HOST = os.environ["DB_HOST"]
# DB_NAME também está nesta mesma página
DB_NAME = os.environ["DB_NAME"]
# Criar os secrets em Secrets Manager (vai dar erro, mas basta dar Refresh)
SECRET_ARN = os.environ["SECRET_ARN"]

DB_PORT = 3306

# Cliente do AWS Secrets Manager
secrets_client = boto3.client("secretsmanager")

def obter_credenciais():
    """
    Recupera usuário e senha do AWS Secrets Manager.

    :return: Dicionário contendo o usuário e a senha.
    """
    response = secrets_client.get_secret_value(
        SecretId=SECRET_ARN
    )
    return json.loads(response["SecretString"])


def lambda_handler(event, context):
    '''
    Função Lambda para recuperar credenciais do AWS Secrets Manager.

    :param event: Evento que acionou a função Lambda.
    :param context: Contexto da execução da função Lambda.
    :return: Dicionário contendo o status da execução e as credenciais recuperadas.
    '''
    connection = None

    try:
        # Recupera as credenciais
        credentials = obter_credenciais()
        print(f"Host: {DB_HOST}")
        print(f"Database: {DB_NAME}")
        print(f"Secret ARN: {SECRET_ARN}")
        print(f"Credenciais: {credentials}")
        print(f'Username: {credentials["username"]}')
        print(f'Password: {credentials["password"]}')

        return {
            "statusCode": 200,
            "body": json.dumps(credentials, default=str)
        }

    except Exception as error:
        print(f"Erro: {error}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(error)
            })
        }

    finally:
        if connection:
            connection.close()
