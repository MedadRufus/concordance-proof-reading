# Concordance Proof Reading Application

This application is used to convert a manaully proofread and edited concordance, that was originally OCR'ed from a
printed concordance, into a html page which is easy to double check. The input is in the ODT file format.

The key features are:
1. All bible verse references are hyperlinks to Bible Gateway verses
2. Also, on hover over the reference, the full verse appears at the tool tip
3. References to non-existant verses appear as as "[REF NOT FOUND]" to make it easy to identify

The hover verses are taken from https://github.com/farskipper/kjv which has the whole KJV bible in a JSON format.

## Comma and Lord / LORD checks

Two proof-reading checks run on every entry and appear in the issues panel, the legend and the text
itself (code in `proofreading_checks.py`, tests in `tests/test_proofreading_checks.py`):

1. **Comma before a reference.** A phrase is followed by a comma and then its reference
   (`according to his a., Mt. 25:15`). Reported as *Missing comma* (`a. Mt. 25:15`) or *Missing space*
   (`a.,Mt. 25:15`) with a red ▾ at the spot. A reference straight after `?` or `!` carries no comma
   anywhere in the concordance, so that is treated as house style, and so is a reference straight after
   the headword (`ADDER (-s) Ps. 58:4`, `DAY of the Lord Is. 2:12`).
2. **Lord / LORD.** In the ODT, small-capital LORD is an `L` followed by a small-capitals span `ord`. The
   small-capitals styles are found by their formatting (`font-variant: small-caps`), not by name, because
   LibreOffice numbers them differently in every file. A phrase's Lord / LORD is compared with the form
   the KJV prints in the verses it cites, and highlighted in purple when none of the cited verses that
   contain a Lord has that form. A phrase can cite several verses and not all of them contain the word,
   so verses with no Lord at all are ignored.

The form the KJV prints in each verse is in `data/lord_forms.json` (6,567 verses). It comes from the Bible
text of `lef-kjvredletter.pdf`, with small capitals restored from the PDF's fonts; kingjamesbibleonline
agrees on all but 2 verses. The `kjv` submodule is not used for this because it differs from the printed
Bible on Lord / LORD in 117 verses.

## HTML View

This is how the html output looks like:
![](docs/demo.png)

## Deployment

Once downloaded to the server, run:
```
git submodule update --init --recursive
pip install -r requirements.txt
python3 -m spacy download en_core_web_sm
```

This application is meant to be deployed via cPanel Python App feature. See [DEPLOY.md](DEPLOY.md)
for details.

## Dev

Run the web application locally with:

```
python3 app.py
```

### CI

All code must pass the CI checks.

You must autoformat your code with:

```sh
black .
isort .
```

Then verify that all Pylint passes with no warnings/errors:

```sh
pylint $(git ls-files '*.py')
```

Run all unittests with:

```sh
pytest --cov=.
```
