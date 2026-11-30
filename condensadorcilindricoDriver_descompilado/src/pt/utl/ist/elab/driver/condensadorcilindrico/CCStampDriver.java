package pt.utl.ist.elab.driver.condensadorcilindrico;

import com.linkare.rec.acquisition.WrongConfigurationException;
import com.linkare.rec.data.config.HardwareAcquisitionConfig;
import com.linkare.rec.data.metadata.HardwareInfo;
import com.linkare.rec.data.synch.DateTime;
import com.linkare.rec.impl.threading.AbstractConditionDecisor;
import com.linkare.rec.impl.threading.IConditionDecisor;
import com.linkare.rec.impl.threading.TimedOutException;
import com.linkare.rec.impl.threading.WaitForConditionResult;
import com.linkare.rec.impl.threading.IConditionDecisor.ConditionResult;
import com.linkare.rec.impl.utils.Defaults;
import java.util.logging.Logger;
import pt.utl.ist.elab.driver.serial.stamp.AbstractStampDriver;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampCommand;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampTranslator;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampTranslatorProcessorManager;
import pt.utl.ist.elab.driver.serial.stamp.transproc.processors.StampConfiguredProcessor;
import pt.utl.ist.elab.driver.serial.stamp.transproc.processors.StampNotConfiguredProcessor;
import pt.utl.ist.elab.driver.serial.stamp.transproc.processors.StampStartProcessor;

public class CCStampDriver extends AbstractStampDriver<CCStampDataSource> {
   private StampCommand stampConfig = null;
   private static final Logger LOGGER = Logger.getLogger(CCStampDriver.class.getName());
   private boolean initing = true;
   private boolean waitingStart = false;
   private boolean wroteStart = false;
   private boolean started = false;
   private boolean stoping = false;
   private boolean reseting = true;

   public CCStampDriver() {
      this.setDriverUniqueID("ELAB_CC_STAMP_V02");
      this.setApplicationNameLockPort("CondCilindrico Stamp Driver V0.2");
      this.setTimeOutPerPort(10000L);
      this.setPortBaudRate(115200);
      this.setWaitForEcho(false);
      this.loadCommandHandlers();
   }

   public void configure(HardwareAcquisitionConfig config, HardwareInfo info) throws WrongConfigurationException {
      String initPosInfo = info.getHardwareParameterValue("StartPosition");
      String initPosConfig = config.getSelectedHardwareParameterValue("StartPosition");
      String endPosInfo = info.getHardwareParameterValue("EndPosition");
      String endPosConfig = config.getSelectedHardwareParameterValue("EndPosition");
      int totalSamples = config.getTotalSamples();
      LOGGER.finest("initPosInfo: " + initPosInfo + " initPosConfig: " + initPosConfig);
      LOGGER.finest("endPosInfo: " + endPosInfo + " endPosConfig: " + endPosConfig);
      LOGGER.finest("totalSamples: " + totalSamples);
      this.fireIDriverStateListenerDriverConfiguring();
      this.stampConfig = new StampCommand(AbstractStampDriver.CONFIG_OUT_STRING);
      this.stampConfig.addCommandData("StartPosition", new Integer(Defaults.defaultIfEmpty(initPosConfig, initPosInfo)));
      this.stampConfig.addCommandData("EndPosition", new Integer(Defaults.defaultIfEmpty(endPosConfig, endPosInfo)));
      this.stampConfig.addCommandData("Numero de Amostras", new Integer(totalSamples));
      StampTranslator translator = StampTranslatorProcessorManager.getTranslator(this.stampConfig);
      if (!translator.translate(this.stampConfig)) {
         throw new WrongConfigurationException("Cannot translate StampCommand!", -1);
      } else {
         config.getChannelsConfig(0).setTotalSamples(config.getTotalSamples());
         config.getChannelsConfig(1).setTotalSamples(config.getTotalSamples());
         this.config = config;
         this.fireIDriverStateListenerDriverConfigured();
      }
   }

   public HardwareAcquisitionConfig getAcquisitionHeader() {
      return this.config;
   }

   protected void loadExtraCommandHandlers() {
      String packageName = this.getClass().getPackage().getName() + ".";
      StampTranslatorProcessorManager.initStampProcessorsTranslators(new String[]{packageName + "processors.StampCCProcessor", packageName + "translators.StampConfigTranslator"});
   }

   public void processCommand(StampCommand cmd) {
      if (cmd != null && cmd.getCommandIdentifier() != null) {
         if (cmd.getCommandIdentifier().equals(AbstractStampDriver.ID_STR)) {
            if (this.waitingStart) {
               LOGGER.fine("Waiting start");
               this.waitingStart = false;
               this.writeMessage(this.stampConfig.getCommand());
               this.wroteStart = false;
               this.fireIDriverStateListenerDriverStarting();
            } else if (this.stoping) {
               LOGGER.fine("stopping");
               this.stoping = false;
               this.fireIDriverStateListenerDriverStoping();
               super.stopDataSource();
            } else if (this.reseting) {
               LOGGER.fine("reseting");
               this.reseting = false;
               this.fireIDriverStateListenerDriverReseted();
               super.stopDataSource();
            } else if (this.started) {
               LOGGER.fine("started");
               this.started = false;
               this.fireIDriverStateListenerDriverStoping();
               this.fireIDriverStateListenerDriverStoped();
               super.stopDataSource();
            } else if (this.initing) {
               LOGGER.fine("initing");
               this.initing = false;
               this.fireIDriverStateListenerDriverReseting();
               this.fireIDriverStateListenerDriverReseted();
            }
         } else if (cmd.getCommandIdentifier().equals(StampStartProcessor.COMMAND_IDENTIFIER)) {
            LOGGER.fine("starting");
            this.started = true;
            this.fireIDriverStateListenerDriverStarted();
            this.config.getChannelsConfig(0).setTimeStart(new DateTime());
            this.config.getChannelsConfig(1).setTimeStart(new DateTime());
            this.config.setTimeStart(new DateTime());
         } else if (cmd.getCommandIdentifier().equals(StampConfiguredProcessor.COMMAND_IDENTIFIER)) {
            LOGGER.fine("configured");
         } else if (cmd.getCommandIdentifier().equals(StampNotConfiguredProcessor.COMMAND_IDENTIFIER)) {
            LOGGER.fine("not configured");
            if (this.waitingStart && this.wroteStart) {
               LOGGER.fine("waiting start but alreadt wrote start");
               this.waitingStart = false;
               this.fireIDriverStateListenerDriverStoped();
               super.stopDataSource();
            } else if (this.started) {
               LOGGER.fine("started2");
               this.started = false;
               this.fireIDriverStateListenerDriverReseting();
               this.fireIDriverStateListenerDriverReseted();
               super.stopDataSource();
            }
         }

      } else {
         LOGGER.info("Can not interpret command " + cmd);
      }
   }

   public void startNow() throws TimedOutException {
      if (this.stampConfig == null) {
         throw new TimedOutException("No configuration available yet!");
      } else {
         this.waitingStart = true;
         WaitForConditionResult.waitForConditionTrue(new AbstractConditionDecisor() {
            public IConditionDecisor.ConditionResult getConditionResult() {
               return !CCStampDriver.this.waitingStart ? ConditionResult.CONDITION_MET_TRUE : ConditionResult.CONDITION_NOT_MET;
            }
         }, 20000L, 500L);
      }
   }
}
