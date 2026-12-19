include libs.mk
LINK := $(CC) $(FLAGS) -s -Wl,--gc-sections -Wl,-z,max-page-size=65536
WRAP := -Wl,--wrap=ares_init_by_sysconfig
probes: minimal.com poll.com libev.com cares.com both.com
minimal.com: minimal.c
	$(LINK) $< -o $@
poll.com: probe.c
	$(LINK) $< -o $@
libev.com: probe.c libev.a
	$(LINK) $(EV) -DUSE_EV $^ -o $@
cares.com: probe.c libcares.a
	$(LINK) $(CA) -DUSE_CA $(WRAP) $^ -o $@
both.com: probe.c libev.a libcares.a
	$(LINK) $(EV) $(CA) -DUSE_EV -DUSE_CA $(WRAP) $^ -o $@
