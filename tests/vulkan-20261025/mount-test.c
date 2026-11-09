#include <sys/mount.h>
#include <stdio.h>
int main(int argc,char **argv){if(argc!=2)return 2;if(mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)||mount(argv[1],"/vendor/lib64/hw",NULL,MS_BIND,NULL)){perror("test namespace mount");return 1;}return 0;}
