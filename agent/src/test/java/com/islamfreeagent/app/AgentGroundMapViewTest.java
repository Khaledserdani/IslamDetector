package com.islamfreeagent.app;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class AgentGroundMapViewTest {
    @Test public void supportsManualAndAutomaticScaleModes() {
        AgentGroundMapView view = new AgentGroundMapView(RuntimeEnvironment.getApplication());
        assertTrue(view.isAutomaticScale());
        view.zoomIn();
        assertFalse(view.isAutomaticScale());
        view.zoomOut();
        assertFalse(view.isAutomaticScale());
        view.useAutomaticScale();
        assertTrue(view.isAutomaticScale());
        view.setScaleState(2.0f, false);
        assertFalse(view.isAutomaticScale());
        view.setScaleState(1.0f, true);
        assertTrue(view.isAutomaticScale());
    }
}
