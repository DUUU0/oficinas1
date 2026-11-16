import textwrap  # biblioteca padrão

DURACAO_LEGENDA = 6.0
DURACAO_MINIMA_LEGENDA = 1.5

LARGURA_PDF, ALTURA_PDF = 595, 842
MARGEM_PDF = 56
LETRAS_POR_LINHA = {16: 48, 10: 90, 11: 70}


def formatar_tempo(segundos, milesimos=False):
    total = int(round(max(segundos, 0) * 1000))
    horas, resto = divmod(total, 3_600_000)
    minutos, resto = divmod(resto, 60_000)
    segundos, ms = divmod(resto, 1000)
    if milesimos:
        return f"{horas:02d}:{minutos:02d}:{segundos:02d}.{ms:03d}"
    if horas:
        return f"{horas}:{minutos:02d}:{segundos:02d}"
    return f"{minutos:02d}:{segundos:02d}"


def salvar_legenda(caminho, legendas, duracao):
    grupos = []
    for inicio, texto in legendas:
        if inicio >= duracao:
            continue
        if grupos and abs(grupos[-1][0] - inicio) < 0.01:
            grupos[-1][1].append(texto)
        else:
            grupos.append((inicio, [texto]))

    partes = ["WEBVTT", ""]
    for i, (inicio, textos) in enumerate(grupos):
        proximo = grupos[i + 1][0] if i + 1 < len(grupos) else duracao
        fim = min(inicio + DURACAO_LEGENDA, proximo, duracao)
        fim = max(fim, min(inicio + DURACAO_MINIMA_LEGENDA, duracao))
        partes += [str(i + 1),
                   f"{formatar_tempo(inicio, True)} --> {formatar_tempo(fim, True)}",
                   "\n".join(t.replace("-->", "->") for t in textos), ""]

    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(partes))


def salvar_texto(caminho, titulo, subtitulo, linhas):
    partes = [titulo, subtitulo, ""]
    if linhas:
        partes += ["Texto do quadro, com o instante do vídeo em que apareceu:", ""]
        partes += [f"[{formatar_tempo(inicio)}] {texto}" for inicio, texto in linhas]
        partes += ["", "Texto completo:", ""] + [texto for _, texto in linhas]
    else:
        partes.append("Nenhum texto foi lido no quadro durante esta aula.")

    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(partes) + "\n")


def escapar_pdf(texto):
    dados = texto.encode("cp1252", errors="replace")
    return dados.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def salvar_pdf(caminho, titulo, subtitulo, linhas):
    textos = [(16, 24, titulo), (10, 18, subtitulo)]
    if linhas:
        textos += [(11, 16, f"[{formatar_tempo(inicio)}] {texto}") for inicio, texto in linhas]
    else:
        textos.append((11, 16, "Nenhum texto foi lido no quadro durante esta aula."))

    paginas, pagina, y = [], [], ALTURA_PDF - MARGEM_PDF
    for tamanho, altura, texto in textos:
        for pedaco in textwrap.wrap(texto, LETRAS_POR_LINHA[tamanho]) or [""]:
            if y - altura < MARGEM_PDF:
                paginas.append(pagina)
                pagina, y = [], ALTURA_PDF - MARGEM_PDF
            y -= altura
            pagina.append(b"BT /F1 %d Tf %d %d Td (%s) Tj ET" % (tamanho, MARGEM_PDF, y, escapar_pdf(pedaco)))
    paginas.append(pagina)

    objetos = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    ids_paginas = []
    for pagina in paginas:
        conteudo = b"\n".join(pagina)
        ids_paginas.append(len(objetos) + 1)
        objetos.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
                       b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>"
                       % (LARGURA_PDF, ALTURA_PDF, len(objetos) + 2))
        objetos.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(conteudo), conteudo))
    objetos[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % i for i in ids_paginas), len(ids_paginas))

    pdf = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for numero, objeto in enumerate(objetos, start=1):
        posicoes.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (numero, objeto)
    inicio_xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % p for p in posicoes)
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio_xref)

    with open(caminho, "wb") as arquivo:
        arquivo.write(pdf)
