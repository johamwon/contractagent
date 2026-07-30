; ============================================================================
;  合同管理 Agent —— Inno Setup 打包脚本
;
;  作用：把「源码 + 窗口化脚本(setup_gui.py / launcher.py / run_hidden.vbs)」封成一个
;        Windows 安装包（.exe）。安装后通过桌面/开始菜单的无控制台快捷方式一键启动；
;        首次启动会弹出窗口化安装向导（setup_gui.py），在图形界面内安装依赖并下载
;        本地模型（约 2GB），之后后台无控制台启动服务。
;        模型文件始终落在用户本机 data\models，不随安装包分发。
;
;  编译：
;    - 安装 Inno Setup（https://jrsoftware.org/isdl.php）
;    - 双击本文件，或运行 packaging\build_installer.bat
; ============================================================================

#define MyAppName "合同管理Agent"
#define MyAppVersion "0.1.0"
#define MyPublisher "ContractAgent"

[Setup]
AppId={{A1B2C3D4-0000-1111-2222-333344445555}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyPublisher}
; 纯本地优先：装到当前用户目录，免管理员权限
PrivilegesRequired=lowest
DefaultDirName={localappdata}\ContractAgent
DefaultGroupName={#MyAppName}
OutputDir=packaging\out
OutputBaseFilename=ContractAgent-Setup
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
; 卸载时清理整个目录（含运行时生成的 data/、.venv）
DirExistsWarning=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Default.isl"

[Files]
; 复制整个项目（排除运行时/大文件/缓存/构建产物）
Source: "..\*"; DestDir: "{app}"; \
  Excludes: "data;.venv;.git;__pycache__;*.pyc;*.pyo;Thumbs.db;.secret.key;.env;.idea;.vscode;node_modules;packaging\out"; \
  Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
; 全程窗口化：通过 wscript 运行 run_hidden.vbs → pyw launcher.py（无黑框）
Name: "{group}\{#MyAppName}"; Filename: "wscript.exe"; Parameters: """{app}\run_hidden.vbs"""; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "wscript.exe"; Parameters: """{app}\run_hidden.vbs"""; WorkingDir: "{app}"
Name: "{group}\安装依赖与模型（窗口）"; Filename: "wscript.exe"; Parameters: """{app}\run_hidden.vbs"" setup_gui.py"; WorkingDir: "{app}"

[Run]
; 可选：安装完成后立即窗口化安装依赖并下载本地模型（约 2GB，需联网）。
; 默认不勾选；即使跳过，首次双击桌面快捷方式也会自动弹出窗口化安装。
Filename: "wscript.exe"; \
  Parameters: """{app}\run_hidden.vbs"" setup_gui.py"; \
  WorkingDir: "{app}"; \
  Description: "立即窗口化安装依赖并下载本地模型（约 2GB，需联网）"; \
  Flags: nowait postinstall skipifdoesntexist unchecked
