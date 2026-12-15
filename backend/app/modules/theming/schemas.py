from pydantic import BaseModel

from app.modules.establishments.models import SeasonalTheme


class ThemeResponse(BaseModel):
    """Thème saisonnier en vigueur.

    ⚠️ `None` n'est pas une absence de réponse : c'est l'apparence HABITUELLE,
    et c'est le cas le plus fréquent de l'année. L'écran doit donc savoir
    distinguer « pas encore chargé » de « aucun thème » — d'où un champ
    toujours présent plutôt qu'un corps vide.

    ⚠️ Le CODE seul, jamais un libellé : le nom du thème s'affiche dans la
    langue du lecteur, donc il vit dans les catalogues du frontend (cf. la
    règle « l'API ne parle aucune langue »).
    """

    theme: SeasonalTheme | None = None


class ThemeUpdateRequest(BaseModel):
    """`theme: null` ÉTEINT le décor — ce n'est pas « inchangé ».

    Contrairement aux `PATCH` partiels du projet (où `None` vaut « ne touche
    à rien »), il n'y a ici qu'un seul champ : un corps sans lui n'aurait
    aucun sens, et c'est un PUT. Éteindre le thème est le geste qu'on fait le
    4 janvier, il doit être aussi simple que l'allumer.
    """

    theme: SeasonalTheme | None = None
