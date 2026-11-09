#define _GNU_SOURCE
#include <sched.h>
#include <sys/mount.h>
#include <stdio.h>
#include <unistd.h>
int main(int argc,char **argv) {
 if(argc<3)return 2;
 if(unshare(CLONE_NEWNS)||mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)||mount(argv[1],"/vendor/lib64/hw",NULL,MS_BIND,NULL)){perror("private driver mount");return 1;}
 execvp(argv[2],argv+2);perror("exec");return 1;
}
