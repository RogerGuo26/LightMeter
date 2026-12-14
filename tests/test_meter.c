// Host tests, independent of the Microchip hardware headers.
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "meter.h"

#define SAME(a,b) assert(strcmp((a),(b)) == 0)
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))

// TI Fig. 8-14 bit positions, computed without the firmware parity masks.
static uint32_t packet(unsigned exponent, uint32_t mantissa, unsigned count)
{
    uint32_t data = (uint32_t)exponent << 28 | mantissa << 8 | count << 4;
    unsigned check = 0;
    for (unsigned i = 4; i < 32; ++i) {
        if ((data >> i) & 1u) {
            check ^= 1u;
            if (i % 2 == 1) check ^= 2u;
            if (i % 4 == 3) check ^= 4u;
            if (i == 11 || i == 19 || i == 27) check ^= 8u;
        }
    }
    return data | check;
}

static bool decode(uint32_t x, uint32_t *codes)
{
    const uint8_t bytes[] = {(uint8_t)(x>>24),(uint8_t)(x>>16),(uint8_t)(x>>8),(uint8_t)x};
    return decode_opt4001(bytes, codes);
}

static void sensor(void)
{
    uint32_t out = 42;
    uint32_t patterns[] = {0,1,8,0x55555,0xabcdef & 0xfffff,0xfffff};
    assert(!decode_opt4001(NULL, &out) && !decode(0,NULL));
    for (unsigned e=0; e<16; ++e) for (unsigned c=0; c<16; ++c)
    for (unsigned i=0; i<COUNT(patterns); ++i) {
        uint32_t raw = packet(e,patterns[i],c);
        out = 42;
        assert(decode(raw,&out) == (e<=8));
        if (e>8) { assert(out==42); continue; }
        assert(out==patterns[i]<<e);
        for (unsigned bit=0; bit<32; ++bit) {
            assert(!decode(raw ^ (UINT32_C(1)<<bit),&out));
            assert(out==patterns[i]<<e);
        }
    }
    // The parity checks do not guarantee freshness or reject every double error.
    assert(decode(packet(1,0,1)^0x500u,&out));
    assert(decode(packet(8,0xfffff,15),&out) && out==268435200u);
}

static void exposure(void)
{
    SAME(choose_shutter(0,56,100),"LO");
    SAME(choose_shutter(159,56,100),"LO");
    SAME(choose_shutter(200,0,100),"ERR");
    SAME(choose_shutter(200,56,0),"ERR");
    SAME(choose_shutter(OPT_MAX_CODES+1,56,100),"ERR");
    SAME(choose_shutter(OPT_MAX_CODES,10,3200),"HI");
    SAME(choose_shutter(160,320,25),"LO");
    SAME(shutter_label(NAN),"ERR");
    SAME(shutter_label(INFINITY),"ERR");
    SAME(shutter_label(0),"ERR");
    SAME(shutter_label(124.99f),"HI");
    SAME(shutter_label(30000002.0f),"LO");
    for (unsigned i=0; i<COUNT(shutters); ++i) {
        SAME(shutter_label((float)shutters[i].usec),shutters[i].label);
        if (i==0) continue;
        double mid = sqrt((double)shutters[i-1].usec * shutters[i].usec);
        SAME(shutter_label((float)(mid*.99999)),shutters[i-1].label);
        SAME(shutter_label((float)(mid*1.00001)),shutters[i].label);
    }
    SAME(shutter_label(1000000.0f),"1s");
    // Equal-stop tie for the 500 and 1000 microsecond pair is irrational.
    double worst=0.;
    for (uint32_t code=160; code<=OPT_MAX_CODES; code+=33179) {
        for (unsigned n=10; n<=320; n+=31) for (unsigned s=25;s<=3200;s*=2) {
            double L=code*0.0004375*LIGHT_CAL_GAIN/0.08176;
            double ref=1e6*12.5*pow(n/10.,2)/(s*L);
            float actual=exposure_us(code,(uint16_t)n,(uint16_t)s);
            assert(fabs(log2(actual/ref)) < 0.000001);
            if (ref<125. || ref>30000000.) continue;
            double best=100.;
            for (unsigned j=0;j<COUNT(shutters);++j)
                best=fmin(best,fabs(log2(shutters[j].usec/ref)));
            const char *label=shutter_label(actual);
            unsigned j=0;
            while (j<COUNT(shutters) && strcmp(label,shutters[j].label)) ++j;
            assert(j<COUNT(shutters));
            double error=fabs(log2(shutters[j].usec/ref));
            assert(error<=best+0.000002);
            worst=fmax(worst,error);
        }
    }
    printf("Host sweep, gain %.2f, largest sampled rounding %.6f EV\n",(double)LIGHT_CAL_GAIN,worst);
}

static void encoder(void)
{
    const int expected[4][4]={{0,1,-1,0},{-1,0,0,1},{1,0,0,-1},{0,-1,1,0}};
    for (unsigned a=0;a<4;++a) for (unsigned b=0;b<4;++b) {
        uint8_t prev=(uint8_t)a;
        int8_t edges=1;
        assert(!quadrature_step((uint8_t)b,&prev,&edges));
        assert(prev==b && edges==((a^b)==3 ? 0 : 1+expected[a][b]));
    }
    uint8_t prev=0, trace[]={1,0,1,3,3,2,0,2,3,1,0,3,0,5,0};
    int8_t edges=0;
    for (unsigned i=0;i<COUNT(trace);++i)
        assert(quadrature_step(trace[i],&prev,&edges) == (i==6?1:i==10?-1:0));
    assert(edges==0 && prev==0);
    assert(add_step(127,1)==127 && add_step(-127,-1)==-127);
    assert(add_step(127,-1)==126 && add_step(-127,1)==-126);
}

int main(void)
{
    sensor();
    exposure();
    encoder();
    return 0;
}
