#include <assert.h>
#include <stdio.h>
#include "mcc_generated_files/i2c_host/src/i2c1.c"

int main(void)
{
    uint8_t tx = 0x11, rx[] = {0,0,0xab};
    I2C1_Initialize();
    I2C1STAT0bits.BFRE = 1;
    assert(I2C1_WriteRead(0x44,&tx,1,rx,2));
    assert(!I2C1_Write(0x44,&tx,1) && I2C1ADB1==0x88);
    I2C1_TX_ISR();
    assert(I2C1TXB==0x11);
    I2C1PIRbits.CNTIF=1;
    I2C1_ISR();
    assert(I2C1ADB1==0x89 && I2C1CNT==2);
    I2C1RXB=1;
    I2C1_RX_ISR();
    I2C1RXB=0x21;
    I2C1_RX_ISR();
    I2C1PIRbits.PCIF=1;
    I2C1_ISR();
    assert(!I2C1_IsBusy() && I2C1_ErrorGet()==I2C_ERROR_NONE);
    assert(rx[0]==1 && rx[1]==0x21 && rx[2]==0xab);
    I2C1_RX_ISR(); // late
    assert(I2C1_ErrorGet()!=I2C_ERROR_NONE);
    assert(I2C1_Read(0x44,rx,2));
    I2C1_RX_ISR();
    I2C1_ISR(); // STOP with one missing byte
    assert(I2C1_ErrorGet()!=I2C_ERROR_NONE);
    assert(I2C1_Read(0x44,rx,2));
    I2C1_RX_ISR(); I2C1_RX_ISR(); I2C1_RX_ISR();
    assert(rx[2]==0xab && I2C1_ErrorGet()!=I2C_ERROR_NONE);
    assert(I2C1_Write(0x44,&tx,1));
    I2C1_TX_ISR(); I2C1_TX_ISR();
    assert(!PIE7bits.I2C1TXIE && I2C1_ErrorGet()!=I2C_ERROR_NONE);
    I2C1_Deinitialize();
    assert(!i2c1Status.busy && !i2c1Status.writePtr && !i2c1Status.readPtr);
    I2C1_Initialize();
    assert(PIE7bits.I2C1TXIE && I2C1_Write(0x44,&tx,1));
    I2C1CON1bits.ACKSTAT=1;
    I2C1_ERROR_ISR();
    I2C1_ISR();
    assert(I2C1_ErrorGet()==I2C_ERROR_ADDR_NACK);
    puts("MCC buffer and error paths OK");
}
