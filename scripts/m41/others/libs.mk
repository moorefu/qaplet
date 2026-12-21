include c-ares-1.34.6/src/lib/Makefile.inc
CC := tc/bin/cosmocc
AR := tc/bin/cosmoar
FLAGS := -Os -fno-strict-aliasing -ffunction-sections -fdata-sections -Werror=implicit-function-declaration
EV := -Ilibev-4.33 -DEV_STANDALONE=1 -DEV_USE_POLL=1 -DEV_USE_SELECT=0 -DEV_USE_EPOLL=0 \
      -DEV_USE_LINUXAIO=0 -DEV_USE_IOURING=0 -DEV_USE_INOTIFY=0 -DEV_USE_SIGNALFD=0 \
      -DEV_USE_EVENTFD=0 -DEV_USE_MONOTONIC=1 -DEV_USE_REALTIME=1
CA := -Ic-ares-1.34.6/include -DCARES_STATICLIB
LIB := c-ares-1.34.6/src/lib

libs: libev.a libcares.a
libev.a: ev.o
	$(AR) rcs $@ $^
ev.o: libev-4.33/ev.c
	$(CC) $(FLAGS) $(EV) -c $< -o $@
libcares.a: $(addprefix obj/,$(CSOURCES:.c=.o))
	$(AR) rcs $@ $^
obj/%.o: $(LIB)/%.c ares_config.h
	mkdir -p $(@D)
	$(CC) $(FLAGS) $(CA) -DHAVE_CONFIG_H -DCARES_BUILDING_LIBRARY -I. -I$(LIB) -I$(LIB)/include -c $< -o $@
