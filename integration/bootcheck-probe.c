#include <stdio.h>
#include <stdlib.h>
#include <sys/utsname.h>

int main(void)
{
    struct utsname system_info;
    if (uname(&system_info) != 0) {
        perror("bootcheck-probe: uname");
        return EXIT_FAILURE;
    }
    printf("BOOTCHECK_PROBE system=%s release=%s machine=%s\n",
           system_info.sysname, system_info.release, system_info.machine);
    return EXIT_SUCCESS;
}
