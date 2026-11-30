"""Teste mínimo: garante que todas as pastas do projeto são importáveis."""

import importlib

import pytest

PACOTES = [
    "config", "database", "models", "factories", "adicionais",
    "strategies", "states", "observers", "repositories", "facade",
]


@pytest.mark.parametrize("nome", PACOTES)
def test_pacote_importavel(nome):
    assert importlib.import_module(nome) is not None
