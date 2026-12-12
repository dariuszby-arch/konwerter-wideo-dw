#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <setupapi.h>
#include <wchar.h>
#include "payload_config.h"

#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
static wchar_t log_path[MAX_PATH];
static wchar_t cache_root[MAX_PATH];
static HWND preparation_window;

static BOOL copy_text(wchar_t *dst,size_t cap,const wchar_t *src) {
    size_t n=wcslen(src);if(n>=cap){SetLastError(ERROR_FILENAME_EXCED_RANGE);return FALSE;}
    CopyMemory(dst,src,(n+1)*sizeof(wchar_t));return TRUE;
}
static BOOL add_text(wchar_t *dst,size_t cap,const wchar_t *src) {
    size_t n=wcslen(dst),m=wcslen(src);if(n+m>=cap){SetLastError(ERROR_FILENAME_EXCED_RANGE);return FALSE;}
    CopyMemory(dst+n,src,(m+1)*sizeof(wchar_t));return TRUE;
}
static BOOL path_join(wchar_t *dst,size_t cap,const wchar_t *base,const wchar_t *leaf) {
    return copy_text(dst,cap,base)&&add_text(dst,cap,L"\\")&&add_text(dst,cap,leaf);
}
static BOOL directory(const wchar_t *path) {
    int result=SHCreateDirectoryExW(NULL,path,NULL);
    if(result!=ERROR_SUCCESS&&result!=ERROR_ALREADY_EXISTS&&result!=ERROR_FILE_EXISTS){SetLastError((DWORD)result);return FALSE;}
    DWORD attr=GetFileAttributesW(path);
    if(attr==INVALID_FILE_ATTRIBUTES||!(attr&FILE_ATTRIBUTE_DIRECTORY)){SetLastError(ERROR_DIRECTORY);return FALSE;}
    return TRUE;
}
static BOOL regular_file(const wchar_t *path) {
    DWORD a=GetFileAttributesW(path);return a!=INVALID_FILE_ATTRIBUTES&&!(a&FILE_ATTRIBUTE_DIRECTORY);
}
static void pump(void) {
    MSG message;while(PeekMessageW(&message,NULL,0,0,PM_REMOVE)){TranslateMessage(&message);DispatchMessageW(&message);}
}
static void show_preparing(void) {
    preparation_window=CreateWindowExW(WS_EX_TOPMOST,L"STATIC",L"Konwerter Wideo GPU 2.6.24\n\nPrzygotowanie pierwszego uruchomienia...\nProgram sam rozpakowuje wszystkie skladniki.",
        WS_OVERLAPPED|WS_CAPTION|WS_VISIBLE|SS_CENTER, CW_USEDEFAULT,CW_USEDEFAULT,520,160,NULL,NULL,GetModuleHandleW(NULL),NULL);
    if(preparation_window){ShowWindow(preparation_window,SW_SHOW);UpdateWindow(preparation_window);pump();}
}
static void diagnostic(const wchar_t *stage,DWORD error,const wchar_t *path) {
    wchar_t text[4096]=L"Konwerter Wideo 2.6.24 GPU 2PASS\r\n\r\n",number[32],system[1024]=L"";
    wsprintfW(number,L"%lu",error);
    FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM|FORMAT_MESSAGE_IGNORE_INSERTS,NULL,error,0,system,COUNT(system),NULL);
    add_text(text,COUNT(text),stage);add_text(text,COUNT(text),L"\r\nWin32: ");add_text(text,COUNT(text),number);
    add_text(text,COUNT(text),L"\r\n");add_text(text,COUNT(text),system);
    if(path){add_text(text,COUNT(text),L"\r\nSciezka: ");add_text(text,COUNT(text),path);}
    if(log_path[0]){
        HANDLE file=CreateFileW(log_path,GENERIC_WRITE,FILE_SHARE_READ,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);
        if(file!=INVALID_HANDLE_VALUE){DWORD written;WORD bom=0xfeff;WriteFile(file,&bom,2,&written,NULL);WriteFile(file,text,(DWORD)(wcslen(text)*sizeof(wchar_t)),&written,NULL);CloseHandle(file);}
        add_text(text,COUNT(text),L"\r\n\r\nDziennik: ");add_text(text,COUNT(text),log_path);
    }
    if(preparation_window){DestroyWindow(preparation_window);preparation_window=NULL;}
    MessageBoxW(NULL,text,L"Konwerter Wideo - blad uruchamiania 2.6.24",MB_ICONERROR);
}
static BOOL safe_name(wchar_t *name) {
    if(!name[0]||name[0]==L'/'||name[0]==L'\\')return FALSE;
    for(wchar_t *p=name;*p;p++){if(*p==L':')return FALSE;if(*p==L'/')*p=L'\\';}
    for(wchar_t *p=name;*p;){wchar_t *end=wcschr(p,L'\\');size_t n=end?(size_t)(end-p):wcslen(p);
        if(!n||(n==1&&p[0]==L'.')||(n==2&&p[0]==L'.'&&p[1]==L'.'))return FALSE;
        if(!end)break;
        p=end+1;
    }return TRUE;
}
typedef struct {DWORD extracted;} ExtractContext;
static UINT CALLBACK cabinet_callback(PVOID context,UINT event,UINT_PTR p1,UINT_PTR p2) {
    (void)p2;pump();
    if(event==SPFILENOTIFY_FILEINCABINET){
        PFILE_IN_CABINET_INFO_W info=(PFILE_IN_CABINET_INFO_W)p1;wchar_t name[MAX_PATH],parent[MAX_PATH];
        if(!copy_text(name,COUNT(name),info->NameInCabinet)||!safe_name(name)||
           !path_join(info->FullTargetName,COUNT(info->FullTargetName),cache_root,name)){
            SetLastError(ERROR_INVALID_NAME);return FILEOP_ABORT;}
        copy_text(parent,COUNT(parent),info->FullTargetName);wchar_t *slash=wcsrchr(parent,L'\\');
        if(slash){*slash=0;if(!directory(parent))return FILEOP_ABORT;}
        return FILEOP_DOIT;
    }
    if(event==SPFILENOTIFY_FILEEXTRACTED){
        PFILEPATHS_W paths=(PFILEPATHS_W)p1;if(paths->Win32Error)return paths->Win32Error;
        ((ExtractContext*)context)->extracted++;return NO_ERROR;
    }
    if(event==SPFILENOTIFY_NEEDNEWCABINET)return ERROR_INVALID_DATA;
    return NO_ERROR;
}
static BOOL cache_complete(void) {
    static const wchar_t *essential[]={L"ready.txt",L"runtime\\python.exe",L"runtime\\python312.dll",L"runtime\\python312.zip",L"runtime\\DLLs\\_tkinter.pyd",L"bootstrap.py",L"Konwerter_Wideo_2_6_18_GPU.py",L"bin\\ffmpeg.exe",L"bin\\ffprobe.exe"};
    wchar_t path[MAX_PATH];for(size_t i=0;i<COUNT(essential);i++)if(!path_join(path,COUNT(path),cache_root,essential[i])||!regular_file(path))return FALSE;
    return TRUE;
}
static BOOL unpack_payload(void) {
    wchar_t cabinet[MAX_PATH],ready[MAX_PATH];
    if(!path_join(cabinet,COUNT(cabinet),cache_root,L"payload.cab")||!path_join(ready,COUNT(ready),cache_root,L"ready.txt"))return FALSE;
    DeleteFileW(ready);
    HRSRC resource=FindResourceW(NULL,MAKEINTRESOURCEW(101),RT_RCDATA);
    if(!resource)return FALSE;
    DWORD size=SizeofResource(NULL,resource);HGLOBAL loaded=LoadResource(NULL,resource);const BYTE *bytes=loaded?LockResource(loaded):NULL;
    if(!bytes||!size){SetLastError(ERROR_RESOURCE_DATA_NOT_FOUND);return FALSE;}
    HANDLE file=CreateFileW(cabinet,GENERIC_WRITE,0,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_TEMPORARY,NULL);
    if(file==INVALID_HANDLE_VALUE)return FALSE;
    DWORD done=0;BOOL ok=TRUE;
    while(done<size){DWORD chunk=size-done;if(chunk>1048576)chunk=1048576;DWORD written=0;
        if(!WriteFile(file,bytes+done,chunk,&written,NULL)||!written){ok=FALSE;break;}done+=written;pump();}
    DWORD error=GetLastError();CloseHandle(file);
    if(!ok){SetLastError(error);return FALSE;}
    ExtractContext context={0};ok=SetupIterateCabinetW(cabinet,0,cabinet_callback,&context);error=GetLastError();DeleteFileW(cabinet);
    if(!ok){SetLastError(error);return FALSE;}
    if(context.extracted!=PAYLOAD_FILE_COUNT){SetLastError(ERROR_INVALID_DATA);return FALSE;}
    file=CreateFileW(ready,GENERIC_WRITE,0,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);
    if(file==INVALID_HANDLE_VALUE)return FALSE;
    DWORD written;ok=WriteFile(file,PAYLOAD_ID,sizeof(PAYLOAD_ID)-1,&written,NULL);error=GetLastError();CloseHandle(file);
    if(!ok||written!=sizeof(PAYLOAD_ID)-1){SetLastError(ok?ERROR_WRITE_FAULT:error);return FALSE;}return cache_complete();
}
static BOOL append_argument(wchar_t *out,size_t *n,const wchar_t *arg) {
    if(*n+4>=32767)return FALSE;
    out[(*n)++]=L'"';
    while(*arg){size_t slashes=0;while(*arg==L'\\'){slashes++;arg++;}
        size_t count=(*arg==L'"'||!*arg)?slashes*2:slashes;
        if(*n+count+4>=32767)return FALSE;
        while(count--)out[(*n)++]=L'\\';
        if(!*arg)break;
        if(*arg==L'"')out[(*n)++]=L'\\';
        out[(*n)++]=*arg++;
    }out[(*n)++]=L'"';out[(*n)++]=L' ';out[*n]=0;return TRUE;
}
static HANDLE copied_standard(DWORD id,DWORD access) {
    HANDLE original=GetStdHandle(id),copy=NULL;
    if(original&&original!=INVALID_HANDLE_VALUE&&DuplicateHandle(GetCurrentProcess(),original,GetCurrentProcess(),&copy,0,TRUE,DUPLICATE_SAME_ACCESS))return copy;
    SECURITY_ATTRIBUTES security={sizeof(security),NULL,TRUE};
    return CreateFileW(L"NUL",access,FILE_SHARE_READ|FILE_SHARE_WRITE,&security,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
}
int WINAPI wWinMain(HINSTANCE a,HINSTANCE b,PWSTR c,int d) {
    (void)a;(void)b;(void)c;(void)d;
    wchar_t exe[32768],base[MAX_PATH],python[MAX_PATH],bootstrap[MAX_PATH],mutex_name[128]=L"Local\\KonwerterWideo_";
    DWORD length=GetModuleFileNameW(NULL,exe,COUNT(exe));if(!length||length>=COUNT(exe))return 2;
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_LOCAL_APPDATA|CSIDL_FLAG_CREATE,NULL,SHGFP_TYPE_CURRENT,base))){diagnostic(L"Nie mozna znalezc folderu danych aplikacji",ERROR_PATH_NOT_FOUND,NULL);return 2;}
    wchar_t common[MAX_PATH];if(!path_join(common,COUNT(common),base,L"KWD")||!directory(common))return 2;
    path_join(log_path,COUNT(log_path),common,L"start_GPU_2_6_21.log");
    if(!path_join(cache_root,COUNT(cache_root),common,PAYLOAD_DIRECTORY)||!directory(cache_root)){diagnostic(L"Nie mozna przygotowac folderu programu",GetLastError(),cache_root);return 2;}
    add_text(mutex_name,COUNT(mutex_name),PAYLOAD_MUTEX);
    HANDLE mutex=CreateMutexW(NULL,FALSE,mutex_name);
    if(!mutex){diagnostic(L"Nie mozna zablokowac przygotowania programu",GetLastError(),cache_root);return 2;}
    DWORD wait=WaitForSingleObject(mutex,INFINITE);
    if(wait!=WAIT_OBJECT_0&&wait!=WAIT_ABANDONED){diagnostic(L"Nie mozna uzyskac blokady programu",GetLastError(),cache_root);CloseHandle(mutex);return 2;}
    BOOL ready=cache_complete();
    if(!ready){show_preparing();ready=unpack_payload();}
    DWORD error=GetLastError();ReleaseMutex(mutex);CloseHandle(mutex);
    if(preparation_window){DestroyWindow(preparation_window);preparation_window=NULL;}
    if(!ready){diagnostic(L"Nie mozna rozpakowac skladnikow wbudowanych w EXE",error,cache_root);return 2;}
    if(!path_join(python,COUNT(python),cache_root,L"runtime\\python.exe")||!path_join(bootstrap,COUNT(bootstrap),cache_root,L"bootstrap.py"))return 2;
    if(!SetEnvironmentVariableW(L"KONWERTER_ONEFILE_EXE",exe)){diagnostic(L"Nie mozna ustawic sciezki programu",GetLastError(),exe);return 2;}
    int argc=0;LPWSTR *argv=CommandLineToArgvW(GetCommandLineW(),&argc);
    wchar_t *command=HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,32768*sizeof(wchar_t));size_t n=0;
    BOOL ok=argv&&command&&append_argument(command,&n,python)&&append_argument(command,&n,bootstrap);
    for(int i=1;ok&&i<argc;i++)ok=append_argument(command,&n,argv[i]);
    if(argv)LocalFree(argv);
    if(!ok){diagnostic(L"Zbyt dlugie polecenie uruchomienia",ERROR_FILENAME_EXCED_RANGE,NULL);if(command)HeapFree(GetProcessHeap(),0,command);return 2;}
    STARTUPINFOEXW si;PROCESS_INFORMATION pi;ZeroMemory(&si,sizeof(si));ZeroMemory(&pi,sizeof(pi));si.StartupInfo.cb=sizeof(STARTUPINFOW);
    HANDLE handles[3]={NULL,NULL,NULL};BOOL inherit=FALSE,attribute_initialized=FALSE;DWORD flags=CREATE_NO_WINDOW;SIZE_T attribute_bytes=0;
    DWORD kind=GetFileType(GetStdHandle(STD_OUTPUT_HANDLE));
    if(kind==FILE_TYPE_PIPE||kind==FILE_TYPE_DISK){
        handles[0]=copied_standard(STD_INPUT_HANDLE,GENERIC_READ);handles[1]=copied_standard(STD_OUTPUT_HANDLE,GENERIC_WRITE);handles[2]=copied_standard(STD_ERROR_HANDLE,GENERIC_WRITE);
        if(handles[0]!=INVALID_HANDLE_VALUE&&handles[1]!=INVALID_HANDLE_VALUE&&handles[2]!=INVALID_HANDLE_VALUE){
            InitializeProcThreadAttributeList(NULL,1,0,&attribute_bytes);
            si.lpAttributeList=HeapAlloc(GetProcessHeap(),0,attribute_bytes);
            if(si.lpAttributeList&&InitializeProcThreadAttributeList(si.lpAttributeList,1,0,&attribute_bytes)){
                attribute_initialized=TRUE;
                if(UpdateProcThreadAttribute(si.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_HANDLE_LIST,handles,sizeof(handles),NULL,NULL)){
                    si.StartupInfo.cb=sizeof(si);si.StartupInfo.dwFlags=STARTF_USESTDHANDLES;
                    si.StartupInfo.hStdInput=handles[0];si.StartupInfo.hStdOutput=handles[1];si.StartupInfo.hStdError=handles[2];
                    inherit=TRUE;flags|=EXTENDED_STARTUPINFO_PRESENT;
                }
            }
        }
    }
    ok=CreateProcessW(python,command,NULL,NULL,inherit,flags,NULL,cache_root,&si.StartupInfo,&pi);error=GetLastError();
    if(si.lpAttributeList){if(attribute_initialized)DeleteProcThreadAttributeList(si.lpAttributeList);HeapFree(GetProcessHeap(),0,si.lpAttributeList);}
    for(size_t i=0;i<COUNT(handles);i++)if(handles[i]&&handles[i]!=INVALID_HANDLE_VALUE)CloseHandle(handles[i]);
    HeapFree(GetProcessHeap(),0,command);
    if(!ok){diagnostic(L"Windows nie uruchomil wbudowanego Pythona",error,python);return 2;}
    CloseHandle(pi.hThread);WaitForSingleObject(pi.hProcess,INFINITE);DWORD code=2;GetExitCodeProcess(pi.hProcess,&code);CloseHandle(pi.hProcess);
    if(code>=0x80000000UL)diagnostic(L"Wbudowany Python zakonczyl sie bledem systemowym",code,python);
    return (int)code;
}
