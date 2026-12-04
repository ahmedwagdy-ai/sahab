import sys; sys.path.insert(0,r'C:/Users/Hassan/Desktop/ytdl-app')
import app
o=dict(app.OPT_DEFAULTS); o['folder']='C:\out'
for tr in ('aren','ar','orig','all'):
    print(tr, app.formats({**o,'tracks':tr})[1])
print('mute',app.formats({**o,'kind':'mute'})[1]); print('audio',app.formats({**o,'kind':'audio'})[1])
print(app.parse_range('1-5, 8, 10-12',15), app.parse_range('',4), app.parse_range('20',5))
print(app.items_arg([3,4,5,8,10,11]), app.items_arg([5,4,3]))
full={**o,'subs':True,'sb':['sponsor','intro'],'clipFrom':'1:00','clipTo':'2:30','rate':'3','retry':'inf','cookies':'firefox','tpl':'chan'}
print(app.build_args(full,'C:\out',False))
print(app.build_args(o,'C:\out',True,[3,4,5,8],'C:\a.txt'))
print(app.build_args(o,'C:\out',True,[15,14,13,12,11,10,9,8,7,6,5,4,3,2,1],'C:\a.txt')[-6:])
print(app.build_args({**o,'kind':'audio'},'C:\out',False)[:14])
print(app.est_heur(2063,o)/1048576, app.est_single({'duration':600},o)/1048576)
