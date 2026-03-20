# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
import os, sys
sys.path.insert(0, os.path.abspath("../.."))  # Корінь проєкту у sys.path

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Information System for User Audio Content Management'
copyright = '2026, Dmytro Myronenko'
author = 'Dmytro Myronenko'
release = '1.0.0'

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",  # Авто-генерація з docstrings
    "sphinx.ext.napoleon",  # Google Style → reStructuredText
    "sphinx.ext.viewcode",  # Посилання "View Source" у доках
    "sphinx.ext.intersphinx",  # Крос-посилання на Python/SQLAlchemy docs
    "sphinx_autodoc_typehints",  # Type annotations у документацію
    "myst_parser",  # Підтримка .md файлів
    "sphinx_copybutton",  # Кнопка копіювання коду
]

# Napoleon: налаштування для Google Style
napoleon_google_docstring = True
napoleon_use_admonition_for_examples = True  # Example як виноска
napoleon_use_admonition_for_notes = True

# Autodoc: показувати типи у тілі опису, не лише у підписі
autodoc_typehints = "description"
autodoc_default_options = {
    "members": True,
    "show-inheritance": True,
}

language = 'uk'

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output


html_theme = "furo"  # Сучасна, доступна тема
html_title = "Music API Docs"
html_static_path = ['_static']

# Підтримка .md поруч із .rst
source_suffix = {".rst": "restructuredtext", ".md": "markdown"}
