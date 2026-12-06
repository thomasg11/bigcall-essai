"""Erreur de la vérification, partagée par `verifier` et `conclusion`."""


class ErreurDeVerification(Exception):
    """Erreur du moteur ou de la commande : message court, sans donnée de scénario."""
