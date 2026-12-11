from pathlib import Path
import re
import sys

stage = Path(sys.argv[1])
path = stage/'root/uiinventory.py'
raw = path.read_bytes()
ending = b'\r\n' if b'\r\n' in raw else b'\n'
text = raw.replace(b'\r\n',b'\n')
start = text.index(b'\tdef __OnAutoStackButton(self):')
end = text.index(b'\tdef OpenPickMoneyDialog',start)
old = text[start:end]
assert b'localeInfo.AUTOSTACK_INVENTORY' in old or b'def __AutoStackNext' in old
replacement = b'''\tdef __OnAutoStackButton(self):
\t\tif getattr(self, "autoStackMove", None):
\t\t\treturn
\t\tif uiPrivateShopBuilder.IsBuildingPrivateShop():
\t\t\tchat.AppendChat(chat.CHAT_TYPE_INFO, localeInfo.MOVE_ITEM_FAILURE_PRIVATE_SHOP)
\t\t\treturn
\t\tself.autoStackChanged = False
\t\tself.__AutoStackNext()

\tdef __AutoStackNext(self):
\t\tdestinations = {}
\t\tfor slot in xrange(player.INVENTORY_MAX_NUM):
\t\t\tvnum = player.GetItemIndex(slot)
\t\t\tif not vnum:
\t\t\t\tcontinue
\t\t\titem.SelectItem(vnum)
\t\t\tif not item.IsFlag(item.ITEM_FLAG_STACKABLE) or item.IsAntiFlag(item.ITEM_ANTIFLAG_STACK):
\t\t\t\tcontinue
\t\t\tcount = player.GetItemCount(slot)
\t\t\tmaximum = item.GetItemMaxStack()
\t\t\tsockets = tuple(player.GetItemMetinSocket(slot, i) for i in xrange(player.METIN_SOCKET_MAX_NUM))
\t\t\tattributes = tuple(player.GetItemAttribute(slot, i) for i in xrange(player.ATTRIBUTE_SLOT_MAX_NUM))
\t\t\tkey = (vnum, sockets, attributes)
\t\t\tif key in destinations:
\t\t\t\tdestination, current = destinations[key]
\t\t\t\tamount = min(count, maximum - current)
\t\t\t\tif amount > 0:
\t\t\t\t\tself.autoStackMove = (slot, destination, count - amount, current + amount, vnum, app.GetTime() + 4.0)
\t\t\t\t\tself.__SendMoveItemPacket(slot, destination, amount)
\t\t\t\t\treturn
\t\t\tif 0 < count < maximum:
\t\t\t\tdestinations[key] = (slot, count)
\t\tmessage = localeInfo.AUTOSTACK_INVENTORY if self.autoStackChanged else localeInfo.AUTOSTACK_INVENTORY_EMPTY
\t\tchat.AppendChat(chat.CHAT_TYPE_INFO, message)

\tdef OnUpdate(self):
\t\tmove = getattr(self, "autoStackMove", None)
\t\tif not move:
\t\t\treturn
\t\tsource, destination, sourceCount, destCount, vnum, deadline = move
\t\tif (player.GetItemIndex(destination) == vnum and player.GetItemCount(destination) == destCount
\t\t\t\tand player.GetItemCount(source) == sourceCount):
\t\t\tself.autoStackChanged = True
\t\t\tself.autoStackMove = None
\t\t\tself.__AutoStackNext()
\t\telif app.GetTime() >= deadline:
\t\t\tself.autoStackMove = None
\t\t\tmessage = localeInfo.AUTOSTACK_INVENTORY if self.autoStackChanged else localeInfo.AUTOSTACK_INVENTORY_FAILED
\t\t\tchat.AppendChat(chat.CHAT_TYPE_INFO, message)

'''
path.write_bytes((text[:start]+replacement+text[end:]).replace(b'\n',ending))

messages = {
    'tr': ('cp1254','Aynı nesneleri birleştir','Aynı nesneler birleştirildi.',
           'Birleştirilecek nesne bulunamadı.','Nesneler birleştirilemedi.'),
    'en': ('cp1252','Stack identical items','Identical items stacked.',
           'No items to stack.','Items could not be stacked.'),
}
for lang,(encoding,tool,done,empty,failed) in messages.items():
    folder = stage/'locale/locale'/lang
    for file, values in (
        ('locale_interface.txt',{'INVENTORY_AUTOSTACK':tool}),
        ('locale_game.txt',{'AUTOSTACK_INVENTORY':done,'AUTOSTACK_INVENTORY_EMPTY':empty,'AUTOSTACK_INVENTORY_FAILED':failed}),
    ):
        path = folder/file
        raw = path.read_bytes()
        ending = b'\r\n' if b'\r\n' in raw else b'\n'
        for key,value in values.items():
            line = key.encode()+b'\t'+value.encode(encoding)
            pattern = rb'(?m)^'+key.encode()+rb'\t[^\r\n]*'
            if re.search(pattern,raw):
                raw, count = re.subn(pattern,lambda _:line,raw)
                assert count==1,key
            else:
                raw = raw.rstrip(b'\r\n')+ending+line+ending
        path.write_bytes(raw)
