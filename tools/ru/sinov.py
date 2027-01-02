"""tools/ru/vikiteka.py ning tarmoqsiz sinovi. Ishga tushirish: python3 tools/ru/sinov.py"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vikiteka as v

# bosh kelishik
for tail, want in [('Александра Ивановича Куприна', 'Александр Иванович Куприн'), ('Жюля Верна', 'Жюль Верн'),
                   ('Льва Николаевича Толстого', 'Лев Николаевич Толстой'), ('Марка Твена', 'Марк Твен'), ('Чарльза Диккенса', 'Чарльз Диккенс'),
                   ('Николая Васильевича Гоголя', 'Николай Васильевич Гоголь'), ('Анны Андреевны Ахматовой', 'Анна Андреевна Ахматова')]:
    assert v.nominative(tail, ['Проза по авторам', want]) == want, tail
assert v.nominative('Жюля Верна', ['Проза по авторам', 'Писатели Франции']) == ''
assert v.nominative('Семёна Юшкевича', ['Семен Юшкевич']) == 'Семен Юшкевич'

# sarlavha filtrlari
assert v.is_do('На Луне (Циолковский)/ДО') and v.is_do('Х (А)/ВЕ 1889 (ДО)') and v.is_do('Х (ВЕ 1889 ДО)')
assert not v.is_do('Капитанская дочка (Пушкин)/1978 (СО)') and not v.is_do('ДОМ (Чехов)')
r = 'Отцы и дети (Тургенев)'
for s in ('1979 (СО)', 'СО', 'ВТ', 'Версия 2', 'СО/Глава 1', 'ДО'): assert v.is_alt(r, f'{r}/{s}'), s
for s in ('Глава 1', 'Часть I/Глава II'): assert not v.is_alt(r, f'{r}/{s}'), s
assert v.translated('На сцене и за кулисами (Джером; Д’Актиль)') == 1 and v.translated(r) == 0

# turkumlardan belgilar
f = v.fields(['Категория:' + c for c in ('75%', 'Литература 1902 года', 'Русская проза', 'Импорт/lib.ru', 'Тексты редакций',
                                          'Романы по авторам', 'Романы в стихах', 'Переводы Анны Ганзен', 'Романы Жюля Верна', 'Проза Александра Ивановича Куприна')])
assert (f['quality'], f['year'], f['ru'], f['lib'], f['ed'], f['list']) == (75, '1902', 1, 1, 1, 0)
assert f['authors'][0] == 'Проза Александра Ивановича Куприна' and len(f['authors']) == 3
assert v.fields(['Категория:00%'])['quality'] == 0 and v.fields([])['quality'] == ''
parents = {'Проза Александра Ивановича Куприна': ['Александр Иванович Куприн'], 'Переводы Анны Ганзен': ['Анна Ганзен']}
assert v.author_of(f['authors'], parents) == 'Александр Иванович Куприн'
assert v.author_of(['Переводы Анны Ганзен'], parents) == ''

# sahifa turi
head = '<noinclude>{{Отексте\n| АВТОР = Иван Сергеевич Тургенев\n| НАЗВАНИЕ = {{nobr|Отцы и дети}}\n| КАЧЕСТВО = 100%\n}}</noinclude>\n'
assert 'Тургенев' not in v.strip_header(head)
toc = head + f'* [[{r}/Глава 1|Глава I]]\n* [[/Глава 2|Глава II]]\n* [[/1979 (СО)]]\n* [[/Глава 3/]]\n[[Категория:Романы]]\n[[en:Fathers]]\n== См. также ==\n' + 'x ' * 2000
assert v.classify(r, toc) == ('toc', [f'{r}/Глава 1', f'{r}/Глава 2', f'{r}/Глава 3'])
assert v.classify(r, head + 'Он вошёл. ' * 300 + '[[/1]] [[/2]]')[0] == 'text'
assert v.classify(r, head + 'Короткий рассказ с одной [[/Примечания]].') == ('text', [])
lst = '{{СписокРедакцийШапка}}\n* [[/1960 (СО)|изд. 1960]]\n* [[/ДО|дореформенная]]\n* [[' + r + '/Версия 2]]\n'
assert v.classify(r, lst) == ('list', [f'{r}/1960 (СО)', f'{r}/Версия 2'])
assert v.classify(r, '* [[/1960 (СО)]]\n* [[/1979 (СО)]]')[0] == 'list'

# matn o'lchovlari
asl, asw, yat = v.metrics('Мама мыла раму. ' * 20)
assert (asl, asw, yat) == ('3.00', '2.00', 0)
assert v.metrics('Мало слов.') == ('', '', 0)
assert v.metrics('Ма\u0301ма мыла раму - и всё! ' * 20)[0] == '5.00'
assert v.metrics('Въ домъ вошелъ онъ самъ. ' * 10)[2] == 1 and v.metrics('бѣлый снѣгъ въ лѣсу')[2] == 1
assert v.metrics('объявление о съезде ' * 20)[2] == 0

# davomli javoblarda turkumlar birlashadi
pages = {}
v.merge(pages, {'title': 'А', 'ns': 0, 'length': 5, 'categories': [{'title': 'Категория:1'}]})
v.merge(pages, {'title': 'А', 'ns': 0, 'categories': [{'title': 'Категория:2'}]})
assert pages['А']['cats'] == {'Категория:1', 'Категория:2'} and pages['А']['length'] == 5
print('Hamma sinov o‘tdi')
