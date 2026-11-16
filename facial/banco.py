import psycopg  # psycopg (PostgreSQL)

BANCO = {
    "host": "localhost",
    "port": 5432,
    "dbname": "oficinasBD",
    "user": "postgres",
    "password": "postgres",
}

ErroBanco = psycopg.Error


def consultar(sql, parametros=None):
    with psycopg.connect(**BANCO, connect_timeout=5) as conexao:
        return conexao.execute(sql, parametros).fetchall()


def assinatura_fotos():
    return consultar("""
        SELECT f.id, f.professor_id, p.nome, md5(f.encoding)
        FROM face f JOIN professor p ON p.id = f.professor_id
        ORDER BY f.id
    """)


def buscar_fotos():
    return consultar("""
        SELECT f.professor_id, p.nome, md5(f.encoding), f.encoding
        FROM face f JOIN professor p ON p.id = f.professor_id
        ORDER BY f.id
    """)


def gravacao_automatica(professor_id):
    linhas = consultar("SELECT gravacao_automatica FROM professor WHERE id = %s", (professor_id,))
    return bool(linhas) and linhas[0][0] is not False


def salvar_gravacao(nome, professor_id, url_video, url_pdf, url_legenda, created_at):
    return consultar("""
        INSERT INTO gravacao (nome, professor_id, url_video, url_pdf, url_legenda, created_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id
    """, (nome, professor_id, url_video, url_pdf, url_legenda, created_at))[0][0]
