 /*
 * MAIN Generated Driver File
 * 
 * @file main.c
 * 
 * @defgroup main MAIN
 * 
 * @brief This is the generated driver implementation file for the MAIN driver.
 *
 * @version MAIN Driver Version 1.0.2
 *
 * @version Package Version: 3.1.2
*/

/*
? [2026] Microchip Technology Inc. and its subsidiaries.

    Subject to your compliance with these terms, you may use Microchip 
    software and any derivatives exclusively with Microchip products. 
    You are responsible for complying with 3rd party license terms  
    applicable to your use of 3rd party software (including open source  
    software) that may accompany Microchip software. SOFTWARE IS ?AS IS.? 
    NO WARRANTIES, WHETHER EXPRESS, IMPLIED OR STATUTORY, APPLY TO THIS 
    SOFTWARE, INCLUDING ANY IMPLIED WARRANTIES OF NON-INFRINGEMENT,  
    MERCHANTABILITY, OR FITNESS FOR A PARTICULAR PURPOSE. IN NO EVENT 
    WILL MICROCHIP BE LIABLE FOR ANY INDIRECT, SPECIAL, PUNITIVE, 
    INCIDENTAL OR CONSEQUENTIAL LOSS, DAMAGE, COST OR EXPENSE OF ANY 
    KIND WHATSOEVER RELATED TO THE SOFTWARE, HOWEVER CAUSED, EVEN IF 
    MICROCHIP HAS BEEN ADVISED OF THE POSSIBILITY OR THE DAMAGES ARE 
    FORESEEABLE. TO THE FULLEST EXTENT ALLOWED BY LAW, MICROCHIP?S 
    TOTAL LIABILITY ON ALL CLAIMS RELATED TO THE SOFTWARE WILL NOT 
    EXCEED AMOUNT OF FEES, IF ANY, YOU PAID DIRECTLY TO MICROCHIP FOR 
    THIS SOFTWARE.
*/
#include "mcc_generated_files/system/system.h"
#include "meter.h"

#define OPT_ADDRESS       0x44u
#define OPT_RESULT        0x00u
#define OPT_CONTROL       0x0au
#define OPT_INTERRUPT     0x0bu
#define OPT_FLAGS         0x0cu
#define OPT_DEVICE_ID     0x11u
#define OPT_ONE_SHOT      0x3190u  // Auto-range, 25 ms, forced auto-range one-shot.
#define OPT_POWER_DOWN    0x3180u
#define SAMPLE_PERIOD_MS  600u
#define INACTIVITY_MS     30000u
#define SETTINGS_MS       1000u
#define KEY_DEBOUNCE_MS   20u
#define AP_DIRECTION      (-1)
#define ISO_DIRECTION     (-1)
#define COUNT(array)      (sizeof(array) / sizeof((array)[0]))

static const uint16_t apertures10[] = {
    10, 11, 13, 14, 16, 18, 20, 22, 25, 28, 32, 35, 40, 45, 50, 56, 63, 71,
    80, 90, 100, 110, 130, 140, 160, 180, 200, 220, 250, 290, 320
};
static const uint16_t isos[] = {
    25, 32, 40, 50, 64, 80, 100, 125, 160, 200, 250, 320, 400, 500, 640, 800,
    1000, 1250, 1600, 2000, 2500, 3200
};

typedef struct { uint8_t b, d, e, f; } Row;
typedef enum { LIGHT_WAIT, LIGHT_OK, LIGHT_OVER, LIGHT_ERROR } Reading;
typedef enum { PAGE_APERTURE, PAGE_ISO, PAGE_SHUTTER } Page;

static volatile Row frame[7];
static volatile bool display_blank;
static volatile uint16_t ticks;
static volatile int8_t ap_steps, iso_steps;
static volatile bool off_pressed;
static uint8_t scan_row, ap_previous, iso_previous, key_count;
static int8_t ap_edges, iso_edges;
static bool key_down;
static uint8_t ap_index = 15u, iso_index = 6u;  // f/5.6 and ISO 100.

static bool key_pressed(void)
{
    return PORTCbits.RC2 == 0;
}

static uint8_t aperture_ab(void)
{
    uint8_t port = PORTC;
    return (uint8_t)(((port & 1u) << 1) | ((port >> 1) & 1u));
}

static uint8_t iso_ab(void)
{
    return (uint8_t)(PORTA >> 6);
}

static void rows_off(void)
{
    LATA = 0;
    LATCbits.LATC7 = 0;
}

// Called every millisecond from the MCC interrupt dispatcher.
void LightMeter_Tick(void)
{
    ++ticks;
    rows_off();  // Blank the old cathode before changing the columns.
    if (!display_blank) {
        LATB = frame[scan_row].b;
        LATD = frame[scan_row].d;
        LATE = frame[scan_row].e;
        LATF = frame[scan_row].f;
        if (scan_row == 0u) {
            LATCbits.LATC7 = 1;
        } else {
            LATA = (uint8_t)(1u << (scan_row - 1u));
        }
    }
    if (++scan_row == 7u) {
        scan_row = 0;
    }

    int8_t ap = (int8_t)(AP_DIRECTION * quadrature_step(aperture_ab(), &ap_previous, &ap_edges));
    int8_t iso = (int8_t)(ISO_DIRECTION * quadrature_step(iso_ab(), &iso_previous, &iso_edges));
    if (ap_steps > -127 && ap_steps < 127) {
        ap_steps += ap;
    }
    if (iso_steps > -127 && iso_steps < 127) {
        iso_steps += iso;
    }
    if (key_pressed()) {
        if (key_count < KEY_DEBOUNCE_MS) {
            ++key_count;
        }
        if (key_count == KEY_DEBOUNCE_MS && !key_down) {
            key_down = true;
            off_pressed = true;
        }
    } else {
        if (key_count != 0u) {
            --key_count;
        }
        if (key_count == 0u) {
            key_down = false;
        }
    }
}

#define PIX(a,b,c,d,e) (((a) << 12) | ((b) << 9) | ((c) << 6) | ((d) << 3) | (e))

static uint16_t glyph(char ch)
{
    static const uint16_t digits[] = {
        PIX(7,5,5,5,7), PIX(2,6,2,2,7), PIX(7,1,7,4,7), PIX(7,1,7,1,7),
        PIX(5,5,7,1,1), PIX(7,4,7,1,7), PIX(7,4,7,5,7), PIX(7,1,2,2,2),
        PIX(7,5,7,5,7), PIX(7,5,7,1,7)
    };
    if (ch >= '0' && ch <= '9') {
        return digits[ch - '0'];
    }
    switch (ch) {
        case '.': return PIX(0,0,0,0,4);
        case '-': return PIX(0,0,7,0,0);
        case 'F': return PIX(7,4,6,4,4);
        case 'H': return PIX(5,5,7,5,5);
        case 'I': return PIX(7,2,2,2,7);
        case 'L': return PIX(4,4,4,4,7);
        case 'O': return PIX(7,5,5,5,7);
        case 'E': return PIX(7,4,6,4,7);
        case 'R': return PIX(6,5,6,5,5);
        case 's': return PIX(0,7,4,3,7);
        default:  return 0;
    }
}

static void show(const char *text, bool mark_iso)
{
    uint16_t dots[7] = {0};
    uint8_t width = 0;
    for (const char *ch = text; *ch; ++ch) {
        width += (*ch == '.') ? 2u : 4u;
    }
    uint8_t x = (uint8_t)((16u - width) / 2u);
    for (; *text; ++text) {
        uint16_t bits = glyph(*text);
        uint8_t span = (*text == '.') ? 1u : 3u;
        for (uint8_t y = 0; y < 5u; ++y) {
            uint8_t line = (uint8_t)((bits >> (12u - 3u * y)) & 7u);
            for (uint8_t col = 0; col < span; ++col) {
                if (line & (4u >> col)) {
                    dots[y + 1u] |= (uint16_t)(1u << (x + col));
                }
            }
        }
        x += (uint8_t)(span + 1u);
    }
    if (mark_iso) {
        dots[0] = 0x01c0u;
    }
    Row next[7];
    for (uint8_t y = 0; y < 7u; ++y) {
        uint16_t d = dots[y];
        // Net order COL01–COL15 from U1 on the main board.
        next[y].b = (uint8_t)(((d & 0x0008u) >> 1) | ((d & 0x0030u) >> 4) | ((d & 0x0c00u) >> 6));
        next[y].d = (uint8_t)(((d & 0x0003u) << 6) | ((d & 0x0004u) << 3) | ((d & 0x0200u) >> 5));
        next[y].e = (uint8_t)(((d & 0x0080u) >> 7) | ((d & 0x4000u) >> 13));
        next[y].f = (uint8_t)(((d & 0x0040u) >> 6) | ((d & 0x0100u) >> 4) | ((d & 0x3000u) >> 6));
    }
    INTCON0bits.GIE = 0;
    for (uint8_t y = 0; y < 7u; ++y) {
        frame[y] = next[y];
    }
    INTCON0bits.GIE = 1;
}

static char *decimal(char *out, uint16_t value)
{
    uint16_t divisor = 1000;
    while (divisor > 1u && value < divisor) {
        divisor /= 10u;
    }
    do {
        *out++ = (char)('0' + value / divisor);
        value %= divisor;
        divisor /= 10u;
    } while (divisor != 0u);
    *out = '\0';
    return out;
}

static void show_page(Page page, Reading reading, uint32_t codes)
{
    char text[6];
    uint16_t aperture = apertures10[ap_index];
    uint16_t iso = isos[iso_index];
    if (page == PAGE_APERTURE) {
        text[0] = 'F';
        char *end = decimal(text + 1, aperture / 10u);
        if (aperture % 10u != 0u) {
            *end++ = '.';
            *end++ = (char)('0' + aperture % 10u);
            *end = '\0';
        }
        show(text, false);
    } else if (page == PAGE_ISO) {
        decimal(text, iso);
        show(text, true);
    } else {
        show(reading == LIGHT_OK ? choose_shutter(codes, aperture, iso)
             : reading == LIGHT_OVER ? "HI" : reading == LIGHT_ERROR ? "ERR" : "---", false);
    }
}

static uint16_t millis(void)
{
    INTCON0bits.GIE = 0;
    uint16_t now = ticks;
    INTCON0bits.GIE = 1;
    return now;
}

static uint16_t elapsed(uint16_t start)
{
    return (uint16_t)(millis() - start);
}

static void idle_cpu(void)
{
    SLEEP();
    NOP();
}

static void dark_display(void)
{
    INTCON0bits.GIE = 0;
    display_blank = true;
    rows_off();
    LATB = LATD = LATE = LATF = 0;
    INTCON0bits.GIE = 1;
}

static bool bus_transfer(uint8_t *tx, uint8_t tx_size, uint8_t *rx, uint8_t rx_size)
{
    bool started = rx_size == 0u ? I2C1_Write(OPT_ADDRESS, tx, tx_size)
                                 : I2C1_WriteRead(OPT_ADDRESS, tx, tx_size, rx, rx_size);
    uint16_t start = millis();
    while (started && I2C1_IsBusy() && elapsed(start) < 8u) {
        idle_cpu();
    }
    if (started && !I2C1_IsBusy() && I2C1_ErrorGet() == I2C_ERROR_NONE) {
        return true;
    }
    INTCON0bits.GIE = 0;
    I2C1_Deinitialize();
    I2C1_Initialize();
    INTCON0bits.GIE = 1;
    return false;
}

static bool opt_write(uint8_t reg, uint16_t value)
{
    uint8_t data[] = {reg, (uint8_t)(value >> 8), (uint8_t)value};
    return bus_transfer(data, sizeof(data), 0, 0);
}

static bool opt_read(uint8_t reg, uint8_t *data, uint8_t size)
{
    return bus_transfer(&reg, 1, data, size);
}

static bool sensor_init(void)
{
    uint8_t id[2];
    return opt_read(OPT_DEVICE_ID, id, sizeof(id)) && id[0] == 0x01u && id[1] == 0x21u
        && opt_write(OPT_INTERRUPT, 0x8011u);  // Burst reads, INT stays an output.
}

static Reading measure(uint32_t *codes)
{
    uint8_t result[4];
    if (!opt_read(OPT_FLAGS, result, 2) || !opt_write(OPT_CONTROL, OPT_ONE_SHOT)) {
        return LIGHT_ERROR;
    }
    uint16_t start = millis();
    while (elapsed(start) < 25u && !off_pressed) {
        idle_cpu();
    }
    while (elapsed(start) < 60u && !off_pressed) {
        if (!opt_read(OPT_FLAGS, result, 2)) {
            return LIGHT_ERROR;
        }
        if (result[1] & 0x04u) {
            if (result[1] & 0x08u) {
                return LIGHT_OVER;
            }
            return opt_read(OPT_RESULT, result, sizeof(result)) && decode_opt4001(result, codes)
                 ? LIGHT_OK : LIGHT_ERROR;
        }
        idle_cpu();
    }
    return LIGHT_ERROR;
}

static void wait_key(bool pressed)
{
    IOCCPbits.IOCCP2 = !pressed;
    IOCCNbits.IOCCN2 = pressed;
    PIE0bits.IOCIE = 1;
    for (;;) {
        IOCCF = 0;
        if (key_pressed() == pressed) {
            __delay_ms(KEY_DEBOUNCE_MS);
            if (key_pressed() == pressed) {
                break;
            }
        } else {
            idle_cpu();
        }
    }
    PIE0bits.IOCIE = 0;
    IOCCP = IOCCN = IOCCF = 0;
}

static void wake_for_key(void)
{
    INTCON0bits.GIE = 0;
    PIE3bits.TMR0IE = 0;
    T0CON0 = 0;
    I2C1_Deinitialize();
    TRISC |= 0x18u;  // Release SDA and SCL to their external pull-ups in Sleep.
    WPUA = WPUC = 0;
    ANSELA = 0xc0u;
    ANSELC |= 0x03u;
    CPUDOZEbits.IDLEN = 0;  // Full Sleep with RC2 interrupt-on-change wake.
    wait_key(false);
    wait_key(true);
    ANSELA = 0;
    ANSELC &= (uint8_t)~0x03u;
    WPUA = 0xc0u;
    WPUC = 0x03u;
    __delay_us(100);
    ap_previous = aperture_ab();
    iso_previous = iso_ab();
    ap_edges = iso_edges = ap_steps = iso_steps = 0;
    key_count = KEY_DEBOUNCE_MS;
    key_down = true;
    off_pressed = false;
    ticks = scan_row = 0;
    display_blank = true;
    TRISC &= (uint8_t)~0x18u;  // Restore MCC's I2C peripheral pin directions.
    I2C1_Initialize();
    CPUDOZEbits.IDLEN = 1;  // Keep the scan timer and I2C running while the CPU idles.
    T0CON1 = 0x43u;        // Fosc/4 (2 MHz) / 8 = 250 kHz.
    TMR0H = 249;
    TMR0L = 0;
    PIR3bits.TMR0IF = 0;
    PIE3bits.TMR0IE = 1;
    T0CON0 = 0x80u;        // Enable 8-bit periodic mode, 1:1 postscaler.
    INTCON0bits.GIE = 1;
}

static uint8_t adjust(uint8_t index, int8_t steps, uint8_t count)
{
    int16_t next = (int16_t)index + steps;
    return next < 0 ? 0u : next >= count ? (uint8_t)(count - 1u) : (uint8_t)next;
}

static void run_meter(void)
{
    Page page = PAGE_APERTURE;
    Reading reading = LIGHT_WAIT;
    uint32_t codes = 0;
    bool sensor_known = false;
    uint16_t last_action = millis();
    uint16_t page_start = last_action;
    uint16_t last_sample = (uint16_t)(last_action - SAMPLE_PERIOD_MS);
    show_page(page, reading, codes);
    display_blank = false;
    for (;;) {
        INTCON0bits.GIE = 0;
        int8_t ap = ap_steps, iso = iso_steps;
        ap_steps = iso_steps = 0;
        INTCON0bits.GIE = 1;
        if (off_pressed || elapsed(last_action) >= INACTIVITY_MS) {
            break;
        }
        if (ap != 0 || iso != 0) {
            ap_index = adjust(ap_index, ap, COUNT(apertures10));
            iso_index = adjust(iso_index, iso, COUNT(isos));
            page = iso != 0 ? PAGE_ISO : PAGE_APERTURE;
            last_action = page_start = millis();
            show_page(page, reading, codes);
        } else if (page != PAGE_SHUTTER && elapsed(page_start) >= SETTINGS_MS) {
            page = PAGE_SHUTTER;
            show_page(page, reading, codes);
        }
        if (elapsed(last_sample) >= SAMPLE_PERIOD_MS) {
            last_sample = millis();
            dark_display();
            if (!sensor_known) {
                sensor_known = sensor_init();
            }
            reading = sensor_known ? measure(&codes) : LIGHT_ERROR;
            if (reading == LIGHT_ERROR) {
                sensor_known = false;
            }
            if (page == PAGE_SHUTTER) {
                show_page(page, reading, codes);
            }
            display_blank = false;
        }
        idle_cpu();
    }
    dark_display();
    if (sensor_known) {
        opt_write(OPT_CONTROL, OPT_POWER_DOWN);
    }
}

int main(void)
{
    SYSTEM_Initialize();
    rows_off();
    LATB = LATD = LATE = LATF = 0;
    ANSELA = 0xc0u;
    ANSELB = 0x08u;
    ANSELC = 0x23u;
    ANSELD = 0x0fu;
    ANSELE = 0x04u;
    ANSELF = 0x2eu;
    TRISA = 0xc0u;
    TRISB = 0xc8u;          // Leave RB6/RB7 for ICSP.
    TRISC &= 0x7fu;        // Preserve the MCC I2C pin configuration.
    TRISD = 0x0fu;
    TRISE = 0x0cu;
    TRISF = 0x2eu;
    for (;;)
    {
        wake_for_key();
        run_meter();
    }    
}
