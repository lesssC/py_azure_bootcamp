"""Pruebas de regresión de la aplicación chambaYA (src/) en modo demo, sin Azure."""

import os
import sys

import pytest

from services.announcement import estructurar_anuncio
from services.catalog import MOCK_OFFERS, consultar_vacantes_bd, estado_catalogo
from services.matching import agente_match_habilidades


def test_catalogo_demo_sin_sql():
    assert consultar_vacantes_bd() == MOCK_OFFERS
    assert "demo" in estado_catalogo().lower()


def test_ticket_local_sin_openai():
    ticket = agente_match_habilidades("pintura")
    assert "CHAMBAYA - TICKET DE EMPLEO" in ticket
    assert "Habilidad registrada: pintura" in ticket
    assert ticket.count("Teléfono:") == 3


def test_estructurar_anuncio_extrae_campos():
    texto = """URGENTE
    EMPRESA DE ALIMENTOS SOLICITA PERSONAL
    VENTAS
    DISTRIBUCIÓN
    Mayores de 18 años, medio tiempo o tiempo completo
    Pago S/ 1,200 sin experiencia
    Llamar 987654321 previa cita"""
    datos = estructurar_anuncio(texto)
    assert datos["titulo"].upper().startswith("EMPRESA DE ALIMENTOS")
    assert datos["telefono"] == "987654321"
    for fragmento in ("18 años", "medio tiempo", "VENTAS", "1,200", "experiencia", "previa cita"):
        assert fragmento.lower() in datos["requisitos"].lower()


def test_interfaz_streamlit_se_renderiza(raiz):
    pytest.importorskip("streamlit.testing.v1")
    from streamlit.testing.v1 import AppTest

    anterior = os.getcwd()
    # Streamlit reemplaza __main__ por el script; se restaura para no afectar
    # a otras pruebas que usan multiprocessing (spawn en Windows).
    main_original = sys.modules["__main__"]
    os.chdir(raiz / "src")  # la app usa rutas relativas a assets/
    try:
        app = AppTest.from_file(str(raiz / "src" / "app.py"), default_timeout=60).run()
    finally:
        os.chdir(anterior)
        sys.modules["__main__"] = main_original
    assert not app.exception, app.exception
    assert len(app.button) >= 1
