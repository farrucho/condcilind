package pt.utl.ist.elab.driver.condensadorcilindrico;

import com.linkare.rec.data.acquisition.PhysicsValue;
import com.linkare.rec.data.config.ChannelAcquisitionConfig;
import com.linkare.rec.data.config.HardwareAcquisitionConfig;
import com.linkare.rec.impl.data.PhysicsValFactory;
import java.util.logging.Level;
import java.util.logging.Logger;
import pt.utl.ist.elab.driver.serial.stamp.AbstractStampDataSource;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampCommand;

public class CCStampDataSource extends AbstractStampDataSource {
   private int counter = 0;
   private int total_samples = 0;
   private static final Logger LOGGER = Logger.getLogger(CCStampDataSource.class.getName());
   private static final int DISTANCE_CHANNEL_INDEX = 0;
   private static final int CAPACITY_CHANNEL_INDEX = 1;

   public CCStampDataSource() {
   }

   public void processDataCommand(StampCommand cmd) {
      if (cmd != null && cmd.isData() && cmd.getCommandIdentifier() != null) {
         if (cmd.getCommandIdentifier().equals("C")) {
            PhysicsValue[] values = new PhysicsValue[2];

            Float capacity;
            Float distance;
            try {
               capacity = (Float)cmd.getCommandData("CAPACITY");
               distance = (Float)cmd.getCommandData("DISTANCE");
            } catch (ClassCastException e) {
               LOGGER.log(Level.SEVERE, "Couldn't parse the capacity or distance while processing data!", e);
               return;
            }

            float valorDistancia = distance;
            float valorCapacity = capacity;
            ChannelAcquisitionConfig distanceChannel = this.getAcquisitionHeader().getChannelsConfig(0);
            ChannelAcquisitionConfig capacityChannel = this.getAcquisitionHeader().getChannelsConfig(1);
            values[0] = new PhysicsValue(PhysicsValFactory.fromFloat(valorDistancia), distanceChannel.getSelectedScale().getDefaultErrorValue(), distanceChannel.getSelectedScale().getMultiplier());
            values[1] = new PhysicsValue(PhysicsValFactory.fromFloat(valorCapacity), capacityChannel.getSelectedScale().getDefaultErrorValue(), capacityChannel.getSelectedScale().getMultiplier());
            super.addDataRow(values);
            LOGGER.finest("Added two new values as capacity: " + valorCapacity + " and distance: " + valorDistancia);
            ++this.counter;
            if (this.counter == this.total_samples) {
               try {
                  Thread.sleep(1000L);
                  this.setDataSourceEnded();
               } catch (InterruptedException var10) {
               }
            }
         }

      } else {
         LOGGER.finest("discarting a non data or null command");
      }
   }

   public void setAcquisitionHeader(HardwareAcquisitionConfig config) {
      super.setAcquisitionHeader(config);
      this.total_samples = config.getTotalSamples();
   }

   public void stopNow() {
      this.setDataSourceStoped();
   }
}
