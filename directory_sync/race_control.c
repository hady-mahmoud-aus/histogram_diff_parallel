#include <omp.h>
#include <stdio.h>
#include <stdlib.h>

/* Every worker writes a distinct slot in the safe control and the same slot
 * in the injected control. The barrier starts the competing accesses together. */
int main(int argc, char **argv)
{
    if(argc!=3)return 2;
    int inject=atoi(argv[1]),threads=atoi(argv[2]),actual=0;
    if(threads<2||threads>8||(inject!=0&&inject!=1))return 2;
    volatile int slots[8]={0};
    omp_set_dynamic(0);
    #pragma omp parallel num_threads(threads) default(none) shared(slots,inject,actual)
    {
        int id=omp_get_thread_num();
        #pragma omp single
        actual=omp_get_num_threads();
        #pragma omp barrier
        for(int j=0;j<10000;j++)slots[inject?0:id]=j;
    }
    printf("actual=%d slots=%d,%d\n",actual,slots[0],slots[1]);
    return actual==threads?0:3;
}
