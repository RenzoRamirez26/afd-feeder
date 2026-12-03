#pragma once
#include <Arduino.h>
class HX711 { public: void begin(uint8_t,uint8_t){} void set_scale(float){} bool is_ready(){return true;} bool wait_ready_timeout(unsigned long){return true;} float get_units(uint8_t){return 0;} void tare(uint8_t){} void power_down(){} void power_up(){} };
