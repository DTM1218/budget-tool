This is a personal budgeting tool.

Be sure to also include pyicloud, either through pip or the source repo if there's an authentication issue:
1. `git clone https://github.com/picklepete/pyicloud.git`
2. `mv -r pyicloud pyicloud-git`
3. `ln -s pyicloud-git/pyicloud pyicloud` or `New-Item -Path .\pyicloud -ItemType SymbolicLink -Value .\pyicloud-git\pyicloud`
