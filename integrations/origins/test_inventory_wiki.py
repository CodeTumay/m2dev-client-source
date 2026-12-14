"""Run without loading the game engine or changing player data."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

root = Path(__file__).resolve().parents[2]/'client-overlay/assets/root'


def isolated_module(filename, namespace):
    tree=ast.parse((root/filename).read_bytes())
    tree.body=[node for node in tree.body if isinstance(node,(ast.ClassDef,ast.FunctionDef))
               or isinstance(node,ast.Assign) and node.targets[0].id in ('RANKS','_SEARCH_MAP')]
    exec(compile(tree,filename,'exec'),namespace)
    return namespace


class Checks(unittest.TestCase):
    def setUp(self):
        self.lang='tr'
        self.ns=isolated_module('classic_suite_ui.py',dict(
            ui=SimpleNamespace(BoardWithTitleBar=object,EditLine=object),
            app=SimpleNamespace(GetLocalePath=lambda:'locale/'+self.lang)))
        self.selected=None
        self.cells={0:12,90:13,91:12,179:13}
        self.ns.update(item=SimpleNamespace(SelectItem=lambda v:setattr(self,'selected',v),
            GetItemName=lambda:{12:'Zırh',13:'Kılıç'}[self.selected],GetItemSize=lambda:(1,2)),
            player=SimpleNamespace(INVENTORY_PAGE_SIZE=45,INVENTORY_PAGE_COUNT=4,
                                  GetItemIndex=lambda i:self.cells.get(i,0)))
        self.ctrl=isolated_module('visual_original_inventory.py',self.ns)['Controls'].__new__(self.ns['Controls'])
        self.ctrl.hidden=set()
        self.ctrl.search=SimpleNamespace(GetText=lambda:self.query,SetText=lambda x:setattr(self,'query',x),KillFocus=lambda:None)
        self.ctrl.inventory=SimpleNamespace(inventoryPageIndex=0,SetInventoryPage=self.page,
            RefreshBagSlotWindow=self.ctrl.Apply,wndItem=SimpleNamespace(ClearSlot=lambda x:None,RefreshSlot=lambda:None))

    def page(self,n):
        self.ctrl.inventory.inventoryPageIndex=n
        self.ctrl.Apply()

    def test_search(self):
        self.query='KILIC'
        self.ctrl.FindFirst()
        self.assertEqual(self.ctrl.inventory.inventoryPageIndex,2)
        self.assertEqual(self.ctrl.hidden,{1,6})
        self.page(3)
        self.assertFalse(self.ctrl.hidden)
        self.query='#12'
        self.ctrl.FindFirst()
        self.assertEqual(self.ctrl.inventory.inventoryPageIndex,0)
        self.query='missing'
        self.ctrl.FindFirst()
        self.assertEqual(self.ctrl.hidden,{0,5})
        self.ctrl.Clear()
        self.assertFalse(self.ctrl.hidden)
        self.assertEqual(len(self.cells),4)

    def test_wiki(self):
        catalog={}
        exec(compile((root/'classic_wiki_data.py').read_bytes(),'catalog','exec'),catalog)
        cls=self.ns['Window']
        w=cls.__new__(cls)
        w.wiki=SimpleNamespace(**{k:v for k,v in catalog.items() if k.isupper()})
        w.Render=lambda *args:setattr(self,'output',args)
        w.wikiType='bosses'
        w.query=''
        w.selected=None
        w.Wiki(1)
        self.assertEqual(self.output[-1],sum(v[3]==0 and v[2]>=4 for v in w.wiki.MOBS.values()))
        self.ns['item_name']=lambda k:str(k)
        for self.lang in ('en','tr'):
            for category,entries in [('items',w.wiki.ITEMS),('mobs',w.wiki.MOBS)]:
                for key in entries:
                    w.SelectWiki(category,key)
                    self.assertTrue(self.output[0])
                    self.assertEqual(self.output[1][0][2],'Back' if self.lang=='en' else 'Geri')


if __name__=='__main__':
    unittest.main()
