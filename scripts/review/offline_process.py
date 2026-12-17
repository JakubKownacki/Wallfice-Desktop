"""Linux-only QA process. Deny new IPv4/IPv6 sockets including loopback. No system changes."""
import errno
import socket
import sys
import runpy
import pyseccomp as seccomp


def main():
    policy=seccomp.SyscallFilter(defaction=seccomp.ALLOW)
    for family in (socket.AF_INET,socket.AF_INET6):
        policy.add_rule(seccomp.ERRNO(errno.EACCES),'socket',seccomp.Arg(0,seccomp.EQ,int(family)))
    policy.load()
    for family in (socket.AF_INET,socket.AF_INET6):
        try:
            with socket.socket(family):
                raise AssertionError('Socket policy inactive')
        except PermissionError as exc:
            assert exc.errno==errno.EACCES
            print(f'OK {family.name} creation denied',flush=True)
    events=[]
    def audit(event,args):
        if event=='socket.__new__' and args[1] in (socket.AF_INET,socket.AF_INET6):
            events.append(event)
    sys.addaudithook(audit)
    sys.argv=sys.argv[1:]
    runpy.run_path(sys.argv[0],run_name='__main__')
    print('Python audit IP socket creation attempts after control probe',len(events),flush=True)


if __name__=='__main__':
    main()
