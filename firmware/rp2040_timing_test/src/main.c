#include <stdio.h>
#include <stdint.h>

#include "pico/stdlib.h"
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/irq.h"
#include "hardware/pio.h"
#include "hardware/pwm.h"
#include "hardware/uart.h"
#include "rev_a_protocol.h"

#include "sample_marker_echo.pio.h"
#include "ads8861_capture.h"

#define TX_TEST_PIN       4u
#define SAMPLE_MARKER_PIN 5u
#define PIO_ECHO_PIN      6u
#define PROTOCOL_UART     uart0
#define PROTOCOL_UART_TX_PIN 0u
#define PROTOCOL_UART_RX_PIN 1u
#define PROTOCOL_UART_BAUD 921600u
#define REV_A_ACTIVE_PROFILE_ID 1u

// Enable only after ADS8861 hardware and analog protection are fitted.
#define ENABLE_ADS8861_CAPTURE 0

// Set to 1 only after ADC rails/reference/input protection and real capture
// have passed the hardware acceptance checklist. Never infer this from a build.
#define ADS8861_HARDWARE_VALIDATED 0
// Physical TX validation is separate from the GP4 logic-only timing test.
#define REV_A_PHYSICAL_TX_VALIDATED 0
#define ENABLE_MEASUREMENT_UART_STREAM \
    (ENABLE_ADS8861_CAPTURE && ADS8861_HARDWARE_VALIDATED && REV_A_PHYSICAL_TX_VALIDATED)

#define PWM_WRAP_VALUE    62499u
#define START_PULSE_US    20u
#define START_RATE_HZ     100u

static const uint16_t sample_delays_us[8] = {
    8u, 12u, 16u, 24u, 36u, 52u, 72u, 100u
};

static rev_a_parser_t command_parser;
static uint slice_num;
static float pwm_divider;
static uint16_t pulse_ticks;
static uint16_t sample_compare_ticks[8];
static volatile uint8_t active_profile_index = 0u;
static volatile uint8_t queued_profile_index = 1u;
static volatile bool running = false;
static volatile uint32_t last_tx_fall_timestamp_us = 0u;
#if ENABLE_ADS8861_CAPTURE
static uint ads8861_sm;
static bool ads8861_ready = false;
static uint16_t ads8861_sweep[ADS8861_SWEEP_SAMPLES];
#endif

static uint16_t us_to_pwm_ticks(uint32_t microseconds) {
    const float tick_hz = (float)clock_get_hz(clk_sys) / pwm_divider;
    const float raw_ticks = ((float)microseconds * tick_hz) / 1000000.0f;
    return (uint16_t)(raw_ticks + 0.5f);
}

static void pwm_wrap_isr(void) {
    pwm_clear_irq(slice_num);

    if (!running) {
        return;
    }

    // At this wrap, the previously queued compare becomes active.
    active_profile_index = queued_profile_index;
    queued_profile_index = (uint8_t)((active_profile_index + 1u) & 0x07u);
    // Precomputed before PWM starts: keep floating-point work out of the ISR.
    // The write is double-buffered and becomes active at the following wrap.
    pwm_set_chan_level(slice_num, PWM_CHAN_B,
                       sample_compare_ticks[queued_profile_index]);
}

static void timing_outputs_stop(void) {
    running = false;
#if ENABLE_ADS8861_CAPTURE
    if (ads8861_ready) {
        // Stop PIO before forcing GP4 low, so STOP cannot look like a TX edge.
        ads8861_capture_stop(pio0, ads8861_sm);
    }
#endif

    pwm_set_irq_enabled(slice_num, false);
    pwm_set_enabled(slice_num, false);

    gpio_set_function(TX_TEST_PIN, GPIO_FUNC_SIO);
    gpio_set_dir(TX_TEST_PIN, GPIO_OUT);
    gpio_put(TX_TEST_PIN, 0);

    gpio_set_function(SAMPLE_MARKER_PIN, GPIO_FUNC_SIO);
    gpio_set_dir(SAMPLE_MARKER_PIN, GPIO_OUT);
    gpio_put(SAMPLE_MARKER_PIN, 1);

    printf("STOP: TX_TEST_PIN forced LOW; sample marker idle HIGH.\n");
}

static uint32_t crc32_iso_hdlc(const uint8_t *data, size_t length) {
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0u; i < length; ++i) {
        crc ^= data[i];
        for (uint8_t bit = 0u; bit < 8u; ++bit) {
            crc = (crc & 1u) != 0u ? (crc >> 1u) ^ 0xEDB88320u : crc >> 1u;
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

static uint32_t active_profile_crc32(void) {
    uint8_t bytes[32];
    for (size_t i = 0u; i < 8u; ++i) {
        const uint32_t delay_ns = (uint32_t)sample_delays_us[i] * 1000u;
        bytes[i * 4u] = (uint8_t)(delay_ns & 0xFFu);
        bytes[i * 4u + 1u] = (uint8_t)((delay_ns >> 8u) & 0xFFu);
        bytes[i * 4u + 2u] = (uint8_t)((delay_ns >> 16u) & 0xFFu);
        bytes[i * 4u + 3u] = (uint8_t)(delay_ns >> 24u);
    }
    return crc32_iso_hdlc(bytes, sizeof(bytes));
}

static void protocol_send_ack(uint8_t command_type, uint8_t status, uint8_t reason) {
    const rev_a_ack_t ack = { command_type, status, reason };
    uint8_t frame[REV_A_MAX_ACK_FRAME_SIZE];
    size_t frame_length = 0u;
    if (rev_a_encode_ack(&ack, frame, sizeof(frame), &frame_length)) {
        uart_write_blocking(PROTOCOL_UART, frame, frame_length);
    }
}

static void protocol_send_device_info(void) {
    rev_a_device_info_t info = {0};
    info.hw_rev = 0u;
    info.fw_major = 0u;
    info.fw_minor = 2u;
    info.fw_patch = 0u;
#if ADS8861_HARDWARE_VALIDATED
    info.adc_model_id = REV_A_ADC_ADS8861;
    info.sample_format_id = REV_A_SAMPLE_TWOS_COMPLEMENT;
    info.adc_resolution_bits = 16u;
    info.adc_input_mode_id = REV_A_INPUT_DIFFERENTIAL;
    // Zero is the protocol's explicit unknown/unmeasured reference sentinel.
    info.adc_vref_uv = 0u;
#else
    info.adc_model_id = REV_A_ADC_NONE;
    info.sample_format_id = REV_A_SAMPLE_UNKNOWN;
    info.adc_resolution_bits = 0u;
    info.adc_input_mode_id = REV_A_INPUT_UNKNOWN;
    info.adc_vref_uv = 0u;
#endif
    info.active_profile_id = REV_A_ACTIVE_PROFILE_ID;
    info.profile_crc32 = active_profile_crc32();

    uint8_t frame[25];
    size_t frame_length = 0u;
    if (rev_a_encode_device_info(&info, frame, sizeof(frame), &frame_length)) {
        uart_write_blocking(PROTOCOL_UART, frame, frame_length);
    }
}

#if ENABLE_MEASUREMENT_UART_STREAM
static uint32_t measurement_sequence = 0u;

static void protocol_send_measurement(const uint16_t samples[ADS8861_SWEEP_SAMPLES]) {
    if (samples == NULL) return;

    rev_a_measurement_t measurement = {0};
    measurement.sequence = measurement_sequence++;
    measurement.timestamp_us = last_tx_fall_timestamp_us;
    measurement.profile_id = REV_A_ACTIVE_PROFILE_ID;
    measurement.flags = REV_A_FLAG_PROFILE_VALID | REV_A_FLAG_SWEEP_COMPLETE;
    measurement.pulse_width_ns = START_PULSE_US * 1000u;
    measurement.pulse_rate_hz = START_RATE_HZ;
    measurement.supply_mv = REV_A_INVALID_SUPPLY_MV;
    measurement.tx_current_ma = REV_A_INVALID_CURRENT_MA;
    measurement.temp_centi_c = REV_A_INVALID_TEMPERATURE;
    measurement.valid_mask = 0xFFu;
    measurement.sample_count = ADS8861_SWEEP_SAMPLES;
    for (uint8_t i = 0u; i < ADS8861_SWEEP_SAMPLES; ++i) {
        measurement.samples[i] = samples[i];
    }

    uint8_t frame[REV_A_MAX_FRAME_SIZE];
    size_t frame_length = 0u;
    if (rev_a_encode_measurement(
            &measurement, frame, sizeof(frame), &frame_length)) {
        uart_write_blocking(PROTOCOL_UART, frame, frame_length);
    }
}
#endif

static void protocol_command_callback(void *context, const rev_a_frame_t *frame) {
    (void)context;
    if (frame == NULL) return;
    if (frame->type != REV_A_TYPE_HELLO && frame->type != REV_A_TYPE_GET_INFO
        && frame->type != REV_A_TYPE_START && frame->type != REV_A_TYPE_STOP
        && frame->type != REV_A_TYPE_SET_PROFILE && frame->type != REV_A_TYPE_SELF_TEST) return;
    const rev_a_command_t *command = &frame->value.command;
    switch (frame->type) {
        case REV_A_TYPE_HELLO:
            protocol_send_ack(command->type, REV_A_ACK_STATUS_OK, REV_A_ACK_REASON_NONE);
            break;
        case REV_A_TYPE_GET_INFO:
            protocol_send_ack(command->type, REV_A_ACK_STATUS_OK, REV_A_ACK_REASON_NONE);
            protocol_send_device_info();
            break;
        case REV_A_TYPE_STOP:
            timing_outputs_stop();
            protocol_send_ack(command->type, REV_A_ACK_STATUS_OK, REV_A_ACK_REASON_NONE);
            break;
        case REV_A_TYPE_START:
            protocol_send_ack(command->type, REV_A_ACK_STATUS_REJECTED,
                              REV_A_ACK_REASON_TX_NOT_ARMED);
            break;
        case REV_A_TYPE_SET_PROFILE:
            if (command->profile_id == REV_A_ACTIVE_PROFILE_ID) {
                protocol_send_ack(command->type, REV_A_ACK_STATUS_OK, REV_A_ACK_REASON_NONE);
            } else {
                protocol_send_ack(command->type, REV_A_ACK_STATUS_REJECTED,
                                  REV_A_ACK_REASON_PROFILE_UNKNOWN);
            }
            break;
        case REV_A_TYPE_SELF_TEST:
            protocol_send_ack(command->type, REV_A_ACK_STATUS_UNSUPPORTED,
                              REV_A_ACK_REASON_SELF_TEST_UNAVAILABLE);
            break;
        default:
            protocol_send_ack(command->type, REV_A_ACK_STATUS_UNSUPPORTED,
                              REV_A_ACK_REASON_COMMAND_UNSUPPORTED);
            break;
    }
}

static void tx_test_gpio_callback(uint gpio, uint32_t events) {
    if (gpio == TX_TEST_PIN && (events & GPIO_IRQ_EDGE_FALL) != 0u) {
        // Timestamp the falling edge that starts the eight-window decay sweep.
        // Scope-based characterization is still required for ISR latency.
        last_tx_fall_timestamp_us = time_us_32();
    }
}

static void protocol_uart_init(void) {
    rev_a_parser_init(&command_parser);
    uart_init(PROTOCOL_UART, PROTOCOL_UART_BAUD);
    gpio_set_function(PROTOCOL_UART_TX_PIN, GPIO_FUNC_UART);
    gpio_set_function(PROTOCOL_UART_RX_PIN, GPIO_FUNC_UART);
    uart_set_format(PROTOCOL_UART, 8u, 1u, UART_PARITY_NONE);
    uart_set_hw_flow(PROTOCOL_UART, false, false);
}

static void timing_outputs_start(void) {
    if (running) {
        return;
    }

    // At the standard 125 MHz RP2040 system clock:
    // 125 MHz / 20 / 62500 = exactly 100 Hz.
    // One PWM tick is 160 ns; all eight delays are precomputed.
    if (clock_get_hz(clk_sys) != 125000000u) {
        printf("ERROR: timing test expects 125 MHz system clock; got %u Hz.\n",
               clock_get_hz(clk_sys));
        return;
    }

#if ENABLE_ADS8861_CAPTURE
    if (ads8861_ready && !ads8861_capture_start(pio0, ads8861_sm)) {
        printf("ERROR: ADS8861 capture engine could not be armed.\n");
        return;
    }
#endif

    gpio_set_function(TX_TEST_PIN, GPIO_FUNC_PWM);
    gpio_set_function(SAMPLE_MARKER_PIN, GPIO_FUNC_PWM);
    slice_num = pwm_gpio_to_slice_num(TX_TEST_PIN);
    pwm_divider = 20.0f;

    pulse_ticks = us_to_pwm_ticks(START_PULSE_US);
    for (uint8_t i = 0u; i < 8u; ++i) {
        const uint32_t compare =
            us_to_pwm_ticks(START_PULSE_US + sample_delays_us[i]);
        if (compare >= PWM_WRAP_VALUE) {
            printf("ERROR: sample compare exceeds PWM period.\n");
            return;
        }
        sample_compare_ticks[i] = (uint16_t)compare;
    }
    active_profile_index = 0u;
    queued_profile_index = 1u;

    pwm_config config = pwm_get_default_config();
    pwm_config_set_clkdiv(&config, pwm_divider);
    pwm_config_set_wrap(&config, PWM_WRAP_VALUE);

    pwm_init(slice_num, &config, false);

    pwm_set_chan_level(slice_num, PWM_CHAN_A, pulse_ticks);
    pwm_set_chan_level(slice_num, PWM_CHAN_B, sample_compare_ticks[0]);

    pwm_clear_irq(slice_num);
    pwm_set_irq_enabled(slice_num, true);
    running = true;
    pwm_set_enabled(slice_num, true);
    // Prime the double buffer before the first 10 ms wrap. Without this,
    // profile 0 would be repeated for one extra period at startup.
    pwm_set_chan_level(slice_num, PWM_CHAN_B, sample_compare_ticks[1]);

    printf("RUN: logic-only timing test started. rate=%u Hz, TX pulse=%u us, "
           "PWM tick=160 ns, delay profile=8/12/16/24/36/52/72/100 us.\n",
           START_RATE_HZ, START_PULSE_US);
    printf("Pins: GP4=TX_TEST (logic only), GP5=SAMPLE_MARKER, GP6=PIO_ECHO.\n");
    printf("Do NOT connect GP4 to a gate driver or coil.\n");
}

static void setup_pio_echo(void) {
    PIO pio = pio0;
    const uint sm = pio_claim_unused_sm(pio, true);
    const uint offset = pio_add_program(pio, &sample_marker_echo_program);

    pio_sm_config config = sample_marker_echo_program_get_default_config(offset);
    sm_config_set_set_pins(&config, PIO_ECHO_PIN, 1u);
    sm_config_set_clkdiv(&config, 1.0f);

    pio_gpio_init(pio, PIO_ECHO_PIN);
    pio_sm_set_consecutive_pindirs(pio, sm, PIO_ECHO_PIN, 1u, true);

    gpio_set_input_enabled(SAMPLE_MARKER_PIN, true);

    pio_sm_init(pio, sm, offset, &config);
    pio_sm_set_enabled(pio, sm, true);
}

static void print_help(void) {
    printf("\nISLAM REV A - RP2040 LOGIC TIMING TEST v0.1\n");
    printf("R = start logic-only pulse/marker test\n");
    printf("S = stop and force TX test pin LOW\n");
    printf("I = show status\n");
    printf("? = help\n\n");
}

int main(void) {
    stdio_init_all();
    protocol_uart_init();
    sleep_ms(1800);

    gpio_init(TX_TEST_PIN);
    gpio_set_dir(TX_TEST_PIN, GPIO_OUT);
    gpio_put(TX_TEST_PIN, 0);
    gpio_set_input_enabled(TX_TEST_PIN, true);
    gpio_set_irq_enabled_with_callback(
        TX_TEST_PIN, GPIO_IRQ_EDGE_FALL, true, tx_test_gpio_callback);

    gpio_init(SAMPLE_MARKER_PIN);
    gpio_set_dir(SAMPLE_MARKER_PIN, GPIO_OUT);
    gpio_put(SAMPLE_MARKER_PIN, 1);

    setup_pio_echo();

#if ENABLE_ADS8861_CAPTURE
    ads8861_sm = pio_claim_unused_sm(pio0, true);
    ads8861_ready = ads8861_capture_init(pio0, ads8861_sm);
    printf("ADS8861 PIO capture: %s; arm with R (DIN must be strapped HIGH).\n",
           ads8861_ready ? "configured" : "init failed");
#else
    printf("ADS8861 eight-window PIO capture compiled but disabled; no ADC hardware assumed.\n");
#endif

    slice_num = pwm_gpio_to_slice_num(TX_TEST_PIN);
    irq_set_exclusive_handler(PWM_IRQ_WRAP, pwm_wrap_isr);
    irq_set_enabled(PWM_IRQ_WRAP, true);

    printf("Safe boot: no pulse is generated until command R.\n");
    printf("Protocol UART0: GP0=TX, GP1=RX, 921600 8N1 (provisional pin map).\n");
    printf("GET_INFO reports ADC_NONE; START is rejected until a reviewed TX interlock exists.\n");
    print_help();

    while (true) {
        while (uart_is_readable(PROTOCOL_UART)) {
            const uint8_t byte = (uint8_t)uart_getc(PROTOCOL_UART);
            (void)rev_a_parser_feed(&command_parser, &byte, 1u,
                                    protocol_command_callback, NULL);
        }
        const int ch = getchar_timeout_us(0);
        if (ch == 'R' || ch == 'r') {
            timing_outputs_start();
        } else if (ch == 'S' || ch == 's') {
            timing_outputs_stop();
        } else if (ch == 'I' || ch == 'i') {
            printf("running=%u active_profile=%u queued_profile=%u pulse=%u us rate=%u Hz\n",
                   running ? 1u : 0u, active_profile_index,
                   queued_profile_index,
                   START_PULSE_US, START_RATE_HZ);
        } else if (ch == '?' || ch == 'h' || ch == 'H') {
            print_help();
        }
#if ENABLE_ADS8861_CAPTURE
        if (ads8861_ready) {
            const ads8861_sweep_result_t sweep_result =
                ads8861_capture_try_read_sweep(pio0, ads8861_sm, ads8861_sweep);
            if (sweep_result != ADS8861_SWEEP_NOT_READY) {
                printf("ADS8861_SWEEP_RAW16=");
                for (uint8_t i = 0u; i < ADS8861_SWEEP_SAMPLES; ++i) {
                    printf("%s%04X", (i == 0u) ? "" : ",", ads8861_sweep[i]);
                }
                printf("\n");
#if ENABLE_MEASUREMENT_UART_STREAM
                protocol_send_measurement(ads8861_sweep);
#endif
            }
            if (sweep_result == ADS8861_SWEEP_READY_REARM_FAILED) {
                printf("ERROR: ADS8861 sweep captured, but re-arm failed; stopping timing outputs.\n");
                timing_outputs_stop();
            }
        }
#endif
        tight_loop_contents();
    }
}
