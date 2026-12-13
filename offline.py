import ctypes as c,os,socket,errno,sys
lib=c.CDLL('libseccomp.so.2')
lib.seccomp_init.restype=c.c_void_p
ctx=c.c_void_p(lib.seccomp_init(0x7fff0000))
assert ctx.value
for name in (b'socket',b'connect'):
 assert lib.seccomp_rule_add(ctx,0x50000|errno.EACCES,lib.seccomp_syscall_resolve_name(name),0)==0
assert lib.seccomp_load(ctx)==0
try: socket.socket()
except PermissionError: print('Socket denial confirmed',flush=True)
else: raise RuntimeError
os.execvp(sys.argv[1],sys.argv[1:])
