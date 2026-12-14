// Host-only register variables. No electrical, peripheral or cycle simulation.
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#define __delay_us(x) ((void)(x))
#define __nop() ((void)0)
uint8_t I2C1CON0,I2C1CON1,I2C1CON2,I2C1CLK,I2C1PIR,I2C1PIE,I2C1ERR,I2C1CNT;
uint8_t RC3I2C,RC4I2C,I2C1ADB1,I2C1STAT1,I2C1TXB,I2C1RXB;
struct { int EN,RSEN,S; } I2C1CON0bits;
struct { int ACKSTAT; } I2C1CON1bits;
struct { int BCLIF,BTOIF,NACKIE,NACKIF; } I2C1ERRbits;
struct { int CNTIE,PCIE,RSCIE,SCIE; } I2C1PIEbits;
struct { int CNTIF,PCIF,RSCIF,SCIF; } I2C1PIRbits;
struct { int BFRE,D; } I2C1STAT0bits;
struct { int CLRBF; } I2C1STAT1bits;
struct { int I2C1EIE,I2C1IE,I2C1RXIE,I2C1TXIE; } PIE7bits;
