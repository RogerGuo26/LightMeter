// Exercise actual PIC application logic with scripted input and a fake bus.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "mcc_generated_files/i2c_host/i2c1.h"
#define SYSTEM_H
#define SYSTEM_Initialize() ((void)0)
#define __delay_ms(x) ((void)(x))
#define __delay_us(x) ((void)(x))
#define NOP() ((void)0)
static void tick(void);
#define SLEEP() tick()
uint8_t LATA,LATB,LATD,LATE,LATF,PORTA,PORTC,WPUA,WPUC,IOCCP,IOCCN,IOCCF;
uint8_t T0CON0,T0CON1,TMR0H,TMR0L,ANSELA,ANSELB,ANSELC,ANSELD,ANSELE,ANSELF;
uint8_t TRISA,TRISB,TRISC,TRISD,TRISE,TRISF;
struct { int IDLEN; } CPUDOZEbits;
struct { int GIE; } INTCON0bits;
struct { int LATC7; } LATCbits;
struct { int IOCCN2; } IOCCNbits;
struct { int IOCCP2; } IOCCPbits;
struct { int IOCIE; } PIE0bits;
struct { int TMR0IE; } PIE3bits;
struct { int TMR0IF; } PIR3bits;
struct { int RC2; } PORTCbits;

#define METER_DIAGNOSTICS
#define main pic_main
#include "main.c"
#undef main

static enum { GOOD, WRONG_ID, CRC, REPLAY, SATURATED, NEVER_READY, FLOATING, BUSY, NACK } fault;
static unsigned counter;
static unsigned now, release_at, stop_at, shots, resets, fired;

static void tick(void)
{
    assert(++now<40000);
    PORTCbits.RC2=now>=release_at && now<stop_at;
    LightMeter_Tick();
    if (display_blank) assert(!LATA && !LATCbits.LATC7);
}

bool I2C1_Write(uint16_t addr,uint8_t *tx,size_t size)
{
    assert(addr==0x44 && size==3 && display_blank);
    if (tx[0]==0x0a && (tx[2]&0x10)) {
        assert(tx[1]==0x31 && tx[2]==0xd0);
        ++shots;
        fired=now;
    }
    return true;
}

bool I2C1_WriteRead(uint16_t addr,uint8_t *tx,size_t n,uint8_t *rx,size_t size)
{
    assert(addr==0x44 && n==1 && display_blank);
    memset(rx,0,size);
    switch (*tx) {
    case 0x11: rx[0]=1; rx[1]=fault==WRONG_ID?0:0x21; break;
    case 0x0c:
        if (fault==FLOATING) rx[0]=rx[1]=0xff;
        else if (fault!=NEVER_READY && shots && now-fired>=52)
            rx[1]=fault==SATURATED?12:4;
        break;
    case 0:
        assert(size==4 && now-fired>=52);
        if (fault!=REPLAY) counter=(counter+1)%16;
        rx[1]=0x10;
        rx[3]=(uint8_t)((counter<<4) | (1 ^ __builtin_parity(counter)
                   ^ (__builtin_parity(counter & 10u)<<1) ^ ((counter & 8u)>>1)));
        if (fault==CRC) rx[3]^=1;
        break;
    default: assert(0);
    }
    return true;
}
bool I2C1_IsBusy(void) { return fault==BUSY; }
i2c_host_error_t I2C1_ErrorGet(void) { return fault==NACK?I2C_ERROR_ADDR_NACK:I2C_ERROR_NONE; }
void I2C1_Deinitialize(void) { ++resets; }
void I2C1_Initialize(void) {}

static void scenario(unsigned release, unsigned stop)
{
    release_at=release; stop_at=stop;
    now=shots=ticks=0;
    key_down=true; key_count=KEY_DEBOUNCE_MS; off_pressed=false;
    run_meter();
    assert(display_blank && !LATA && !LATCbits.LATC7);
}

static void row_stats(unsigned *peak, unsigned *pixels)
{
    unsigned sum=0;
    for (unsigned i=0;i<7;++i) {
        Row r=frame[i];
        assert(!(r.b&~0x37) && !(r.d&~0xf0) && !(r.e&~3) && !(r.f&~0xd1));
        unsigned n=__builtin_popcount(r.b)+__builtin_popcount(r.d)
                   +__builtin_popcount(r.e)+__builtin_popcount(r.f);
        if (*peak<n) *peak=n;
        sum+=n;
    }
    if (sum>*pixels) *pixels=sum;
}

int main(void)
{
    uint32_t codes=0;
    stop_at=35000; release_at=0; display_blank=true;
    ticks=65520; // both the conversion and tick difference cross wrap
    assert(sensor_init() && measure(&codes)==LIGHT_OK && codes==4096 && now==52);
    fault=REPLAY; assert(measure(&codes)==LIGHT_ERROR);
    fault=CRC; assert(measure(&codes)==LIGHT_ERROR);
    fault=SATURATED; assert(measure(&codes)==LIGHT_OVER);
    fault=FLOATING; assert(measure(&codes)==LIGHT_ERROR);
    fault=NEVER_READY;
    unsigned start=now;
    assert(measure(&codes)==LIGHT_ERROR && now-start==READY_TIMEOUT_MS);
    fault=WRONG_ID; assert(!sensor_init());
    fault=BUSY; start=now;
    assert(!sensor_init() && resets==1 && now-start==16);
    fault=NACK; assert(!sensor_init() && resets==2);
    fault=GOOD;
    scenario(50,2000);
    assert(shots==4 && !held && meter_sample.codes==4096);
    scenario(700,3000);
    assert(shots==1 && held && fired>=1300 && meter_sample.status==LIGHT_OK);
    fault=CRC;
    scenario(720,3000);
    assert(shots==1 && held && meter_sample.status==LIGHT_ERROR && !meter_sample.codes);
    fault=GOOD;
    scenario(31000,36000);
    assert(now==INACTIVITY_MS && shots==0);
    scenario(100,36000);
    assert(now==INACTIVITY_MS && shots==50 && meter_sample.status==LIGHT_OK);
    scenario(30,50);
    assert(now<100 && off_pressed);
    assert(adjust(0,-127,31)==0 && adjust(30,127,31)==30);
    unsigned peak=0,pixels=0;
    held=true;
    for (ap_index=0;ap_index<COUNT(apertures10);++ap_index) {
        show_page(PAGE_APERTURE,LIGHT_WAIT,0); row_stats(&peak,&pixels);
    }
    ap_index=15;
    for (iso_index=0;iso_index<COUNT(isos);++iso_index) {
        show_page(PAGE_ISO,LIGHT_WAIT,0); row_stats(&peak,&pixels);
    }
    for (unsigned i=0;i<COUNT(shutters);++i) {
        show(shutters[i].label,false); row_stats(&peak,&pixels);
    }
    printf("Control paths OK. Held UI peak %u simultaneous pixels, max %u per frame\n",peak,pixels);
}
