from beancount.core import data
import beangulp
from beangulp.importers import csv
from beangulp.testing import main

class TDcheckingImporter(beangulp.Importer):
    def __init__(self, account):
        super().__init__()
        self.account = account

    def identify(self, filepath):
        return super().identify(filepath)



if __name__ == '__main__':
    importer  = TDcheckingImporter("Assets:TD:Czeching")
    main(importer)