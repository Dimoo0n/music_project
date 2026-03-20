## Необхідно встановити наступні залежності:
```
pip install sphinx furo myst-parser sphinx-copybutton sphinx-autodoc-typehints
```

### Крок 1: Очищення та збірка HTML

Для того, щоб переконатися, що всі зміни застосовані, рекомендується спочатку видалити старі файли збірки, а потім згенерувати нові:

Для Windows (PowerShell/CMD):

```
cd docs
.\make.bat clean
.\make.bat html
```

Для Linux / macOS:
```
cd docs
make clean
make html
```

### Крок 2: Синхронізація зі структурою коду
Якщо ви додали нові модулі, папки або файли в директорію src/, потрібно оновити файли дескрипторів:

```
# Виконувати з папки docs/
sphinx-apidoc -o source/ ../src/
```
### Після успішної збірки документація буде доступна за шляхом:
```
docs/build/html/index.html
```
