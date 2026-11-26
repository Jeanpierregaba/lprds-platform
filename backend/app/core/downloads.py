"""
En-têtes d'un fichier à TÉLÉCHARGER — un seul endroit pour les trois exports.

Trois endpoints construisaient `Content-Disposition` à la main, à l'identique
(`f'attachment; filename="{filename}"'`), et le même défaut dormait dans les
trois : **un en-tête HTTP n'est pas de l'UTF-8.** Starlette encode les en-têtes
en latin-1, donc

| Nom de fichier | Avant |
|---|---|
| `bulletin-annuel-2026-Dupont.pdf` | correct |
| `…-Hervé.pdf` | octet latin-1 brut → nom illisible dans le navigateur |
| `…-Ọlá.pdf` | **`UnicodeEncodeError` → 500** |

Le troisième cas n'est pas une curiosité : le bulletin annuel nomme le fichier
d'après le NOM DE FAMILLE de l'enfant, et un parent dont le nom sort du latin-1
n'aurait jamais pu télécharger le bulletin du sien.

⚠️ Le défaut était **structurellement invisible** jusqu'ici : le CORS n'exposait
pas `Content-Disposition`, donc le navigateur ne lisait JAMAIS cet en-tête et
tous les téléchargements retombaient sur leur nom de repli local. Corriger le
CORS, c'est rendre ces trois noms de fichiers load-bearing d'un coup — les deux
corrections ne se séparent pas.

La règle appliquée est **celle de Starlette** (`FileResponse`), déjà en service
sur les onze endpoints de `media_serving.py` : les deux portes doivent dire la
même chose, sinon un média et un export ne se téléchargeraient pas sous la même
forme de nom.
"""

from urllib.parse import quote


def attachment_headers(filename: str) -> dict[str, str]:
    """`Content-Disposition` d'une pièce à télécharger, nom non-ASCII compris.

    `filename*=utf-8''…` (RFC 6266) dès qu'un caractère doit être encodé, et le
    `filename="…"` nu sinon — un nom ASCII garde donc exactement la forme
    historique, lisible par tout intermédiaire.
    """
    encoded = quote(filename)
    if encoded != filename:
        return {"Content-Disposition": f"attachment; filename*=utf-8''{encoded}"}
    return {"Content-Disposition": f'attachment; filename="{filename}"'}
